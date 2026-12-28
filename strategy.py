"""Closed-bar BTCUSDT research simulator. No exchange or account interface."""

import csv
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from math import floor, fsum, isclose, isfinite, sqrt
from pathlib import Path

BAR = 4 * 3600 * 1000
DAY = 6 * BAR
BINANCE_TICK_CHANGE = 1_644_895_800_000  # 2022-02-15 03:30 UTC
CAPITAL = 1000.0
NOTIONAL = 100.0
MARGIN = 0.10


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms // 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def midnight(day: str) -> int:
    return int(datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()) * 1000


def tick(price: float, step: float = 0.10) -> float:
    return round(floor(price / step + 0.5 + 1e-9) * step, 2)


def tick_size(t: int) -> float:
    # Both datasets use 0.10 from this point. Only Binance has earlier bars.
    return 0.01 if t < BINANCE_TICK_CHANGE else 0.10


@dataclass(frozen=True, slots=True)
class Bar:
    t: int
    open: float
    high: float
    low: float
    close: float

    @property
    def span(self):
        # Equal decimal ranges must still tie after floating point subtraction.
        return round(self.high - self.low, 8)


@dataclass(frozen=True, slots=True)
class Signal:
    bar: Bar
    atr: float
    ema: int
    trend: int
    flip: int
    daily: int
    wide: bool
    inside: bool
    nr3: bool
    nr4: bool


@dataclass(frozen=True)
class Config:
    profile: str = "post"
    fee: float = 0.0005
    slippage_ticks: int = 3
    trail: bool = True
    target: bool = False
    time_close: bool = False
    use_funding: bool = True


def load(directory: Path, start: int, end: int, *, funded=True):
    """Refuse broken coverage instead of carrying stale prices or zero funding."""
    bars = []
    with (directory / "bars.csv").open(newline="") as f:
        for row in csv.DictReader(f):
            b = Bar(int(row["open_time"]), *(float(row[k]) for k in ("open", "high", "low", "close")))
            if b.t >= end:
                break
            if b.t % BAR or (bars and b.t != bars[-1].t + BAR):
                raise ValueError(f"Candle gap, duplicate or alignment error at {iso(b.t)}")
            if not (0 < b.low <= b.open <= b.high and b.low <= b.close <= b.high and isfinite(b.high)):
                raise ValueError(f"Invalid candle at {iso(b.t)}")
            bars.append(b)
    if (start >= end or start % BAR or end % BAR or not bars or bars[-1].t + BAR != end
            or bars[0].t + 179 * BAR > start):
        raise ValueError("Check test dates, coverage and 180-bar warm-up")
    funding = {}
    if funded:
        with (directory / "funding.csv").open(newline="") as f:
            for row in csv.DictReader(f):
                t = int(row["time"])
                if start <= t < end:
                    rate, mark = float(row["rate"]), float(row["mark"])
                    if t in funding or not isfinite(rate) or not (0 < mark < float("inf")):
                        raise ValueError(f"Invalid funding event at {iso(t)}")
                    funding[t] = (rate, mark)
        expected = {t for t in range(start, end, BAR) if t % (2 * BAR) == 0}
        if funding.keys() != expected:
            raise ValueError(f"Funding gap or off-grid event at {iso(min(expected ^ funding.keys()))}")
    return [s for s in indicators(bars) if s.bar.t >= start], funding


class Supertrend:
    """Sign convention here is +1 for bullish, -1 for bearish."""

    def __init__(self, factor):
        self.factor = factor
        self.upper = self.lower = None
        self.side = -1

    def update(self, bar, prev_close, atr):
        center = (bar.high + bar.low) / 2
        hi, lo = center + self.factor * atr, center - self.factor * atr
        if self.upper is not None:
            if prev_close <= self.upper:
                hi = min(hi, self.upper)
            if prev_close >= self.lower:
                lo = max(lo, self.lower)
            if self.side < 0 and bar.close > hi:
                self.side = 1
            elif self.side > 0 and bar.close < lo:
                self.side = -1
        self.upper, self.lower = hi, lo
        return self.side


def indicators(bars):
    """Single forward pass. Only fully completed UTC days update the bias."""
    entry, exit_st = Supertrend(5.2), Supertrend(1.3)
    atr10 = atr14 = daily = 0
    fast = slow = prev = bars[0].close
    widths = deque(maxlen=10)
    closes = deque(maxlen=10)
    prior = deque(maxlen=4)
    day_open = None
    for i, b in enumerate(bars):
        if b.t % DAY == 0:
            day_open = b.open
        tr = max(b.high, prev) - min(b.low, prev)
        atr10 += (tr - atr10) / min(i + 1, 10)
        atr14 += (tr - atr14) / min(i + 1, 14)
        fast += 2 / 8 * (b.close - fast)
        slow += 2 / 181 * (b.close - slow)
        closes.append(b.close)
        if i >= 9:
            avg = fsum(closes) / 10
            width = 4 * sqrt(fsum((x - avg) ** 2 for x in closes) / 10)
            widths.append(width)
            trend = entry.update(b, prev, atr10)
            old = exit_st.side
            new = exit_st.update(b, prev, atr10)
            flip = new if old != new else 0
        if i >= 179:
            last = bars[i - 1]
            yield Signal(
                b, atr14, (fast > slow) - (fast < slow), trend, flip, daily,
                width > fsum(widths) / 10, b.high < last.high and b.low > last.low,
                b.span < min(list(prior)[1:]), b.span < min(prior),
            )
        prior.append(b.span)
        prev = b.close
        if (b.t + BAR) % DAY == 0 and day_open is not None:
            daily = 1 if b.close >= day_open else -1


def direction(s: Signal, profile: str, *, require_pattern=True) -> int:
    """When sampling controls, keep all gates except NR and inside-bar timing."""
    if profile == "author":
        if require_pattern and not s.nr4:
            return 0
        if s.ema == 1:  # Published NR-only long shortcut.
            return 1
        if s.ema == s.trend == -1 and (s.inside or not require_pattern):
            return -1
        return 0
    if profile not in ("strict", "post"):
        raise ValueError(f"Unknown profile {profile}")
    if require_pattern and not (s.inside and s.nr3):
        return 0
    if profile == "post" and not s.wide:
        return 0
    return s.ema if s.trend == s.ema == s.daily else 0


@dataclass(slots=True)
class Leg:
    id: int
    side: int
    opened: int
    fill: float
    risk: float
    stop: float
    qty: float
    entry_fee: float
    funding: float = 0.0
    be: bool = False

    def pnl(self, price):
        return self.side * (price - self.fill) * self.qty

    def exit(self, s, cfg):
        """Return (reason, fill). Only the prior stop can execute intrabar."""
        b, d = s.bar, self.side
        step = tick_size(b.t + BAR)
        slip = d * cfg.slippage_ticks * step
        favorable, adverse = (b.high, b.low) if d == 1 else (b.low, b.high)
        if d * (adverse - self.stop) <= 0:
            level = b.open if d * (b.open - self.stop) < 0 else self.stop
            reason = "stop" if not self.be else ("break_even" if self.stop == self.fill else "trail")
            return reason, round(level - d * cfg.slippage_ticks * tick_size(b.t), 2)
        target = tick(self.fill + d * 2 * self.risk, tick_size(self.opened))
        if cfg.target and d * (favorable - target) >= 0:
            return "target", target
        gain = d * (b.close - self.fill)
        aged = b.t + BAR - self.opened >= 35 * BAR
        if cfg.time_close and aged and gain < 0:
            return "time", tick(b.close - slip, step)
        if s.flip == -d and gain > 0:
            return "supertrend", tick(b.close - slip, step)
        if d * (favorable - self.fill) >= 1.5 * self.risk or (aged and gain >= 0):
            self.be = True
        if self.be:
            floor_gain = max(0.0, gain - 2 * s.atr) if cfg.trail else 0.0
            candidate = tick(self.fill + d * floor_gain, step)
            if d * (candidate - self.stop) > 0:
                self.stop = candidate
            if d * (b.close - self.stop) <= 0:
                return "stop_at_close", tick(b.close - slip, step)
        return None


@dataclass(frozen=True, slots=True)
class Trade:
    leg: Leg
    close_time: int  # End of the bar containing the exit, not an inferred tick time.
    price: float
    exit_fee: float
    reason: str

    @property
    def net(self):
        return self.leg.pnl(self.price) - self.leg.entry_fee - self.exit_fee + self.leg.funding


@dataclass(slots=True)
class Result:
    trades: list[Trade]
    equity: list[float]
    peak_legs: int


def run(signals, funding, cfg=Config(), *, entries=None):
    """Cash reflects both fees and signed funding when incurred. No compounding."""
    if not signals or (entries is not None and len(entries) != len(signals)):
        raise ValueError("Missing or inconsistent signals")
    cash = CAPITAL
    trades, legs, equity = [], [], []
    peak = count = 0
    for i, s in enumerate(signals):
        b = s.bar
        final = i == len(signals) - 1
        step = tick_size(b.t + BAR)
        event = cfg.use_funding and b.t % (2 * BAR) == 0
        if event:
            rate, mark = funding[b.t]
        for leg in legs.copy():
            if event:
                payment = -leg.side * rate * mark * leg.qty
                leg.funding += payment
                cash += payment
            execution = leg.exit(s, cfg)
            if final and not execution:
                execution = "end", tick(b.close - leg.side * cfg.slippage_ticks * step, step)
            if execution:
                reason, price = execution
                fee = leg.qty * price * cfg.fee
                cash += leg.pnl(price) - fee
                trades.append(Trade(leg, b.t + BAR, price, fee, reason))
                legs.remove(leg)

        side = entries[i] if entries is not None else direction(s, cfg.profile)
        if not final and side and len(legs) < 2 and (not legs or legs[0].side == side):
            fill = tick(b.close + side * cfg.slippage_ticks * step, step)
            risk = max(2.5 * s.atr, step)
            stop = tick(b.close - side * risk, step)
            fee = NOTIONAL * cfg.fee
            free = cash + sum(p.pnl(b.close) - p.qty * b.close * MARGIN for p in legs)
            if fill > 0 and stop > 0 and free >= NOTIONAL * MARGIN + fee:
                count += 1
                cash -= fee
                legs.append(Leg(count, side, b.t + BAR, fill, risk, stop, NOTIONAL / fill, fee))
                peak = max(peak, len(legs))
        equity.append(cash + sum(p.pnl(b.close) for p in legs))
    if not isclose(cash - CAPITAL, sum(t.net for t in trades), abs_tol=1e-8):
        raise ArithmeticError("Trade ledger does not reconcile to cash")
    return Result(trades, equity, peak)
