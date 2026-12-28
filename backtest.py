"""Rebuild the published historical research from locally verified market data."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from dataclasses import asdict, replace
from datetime import datetime
from math import ceil
from pathlib import Path
from random import Random

from download import check_hashes
from strategy import BAR, CAPITAL, DAY, Config, direction, iso, load, midnight, run

ROOT = Path(__file__).resolve().parent
CUTOFF = midnight("2026-12-28")
COMMON = midnight("2023-03-24")
SEEDS = 200
BASE = Config()
PROFILES = {
    "Post": BASE,
    "Author inputs": replace(BASE, profile="author"),
    "Strict": replace(BASE, profile="strict"),
}


def drawdown(values):
    high = CAPITAL
    worst = 0.0
    for n in values:
        high = max(n, high)
        worst = min(worst, n / high - 1)
    return 100 * worst


def stats(result):
    pnl = [t.net for t in result.trades]
    wins = [v for v in pnl if v > 0]
    loss = -sum(v for v in pnl if v < 0)
    return {
        "trades": len(pnl),
        "wins": len(wins),
        "win_pct": 100 * len(wins) / len(pnl) if pnl else None,
        "net_usdt": sum(pnl),
        "return_pct": 100 * (result.equity[-1] / CAPITAL - 1),
        "max_drawdown_pct": drawdown(result.equity),
        "profit_factor": sum(wins) / loss if loss else None,
        "fees_paid_usdt": sum(t.leg.entry_fee + t.exit_fee for t in result.trades),
        "funding_cashflow_usdt": sum(t.leg.funding for t in result.trades),
        "long_count": sum(t.leg.side == 1 for t in result.trades),
        "long_net_usdt": sum(t.net for t in result.trades if t.leg.side == 1),
        "short_net_usdt": sum(t.net for t in result.trades if t.leg.side == -1),
        "peak_legs": result.peak_legs,
        "exit_counts": dict(Counter(t.reason for t in result.trades)),
    }


def controls(signals, funding, cfg, actual, runs=SEEDS):
    """Randomize candidate timing within year and side, before applying capacity."""
    pool, counts = defaultdict(list), Counter()
    for i, s in enumerate(signals[:-1]):
        side = direction(s, cfg.profile, require_pattern=False)
        if side:
            key = (iso(s.bar.t)[:4], side)
            pool[key].append(i)
            if direction(s, cfg.profile):
                counts[key] += 1
    returns, trades = [], []
    for seed in range(runs):
        rng = Random(seed)
        choices = [0] * len(signals)
        for key, indices in sorted(pool.items()):
            for j in rng.sample(indices, counts[key]):
                choices[j] = key[1]
        trial = run(signals, funding, cfg, entries=choices)
        returns.append(100 * (trial.equity[-1] / CAPITAL - 1))
        trades.append(len(trial.trades))
    returns.sort()
    return {
        "runs": runs,
        "candidates": sum(counts.values()),
        "min_trades": min(trades),
        "max_trades": max(trades),
        "return_pct_p05": returns[ceil(runs * 0.05) - 1],
        "return_pct_p50": returns[ceil(runs * 0.50) - 1],
        "return_pct_p95": returns[ceil(runs * 0.95) - 1],
        "at_least_actual": sum(r >= actual["return_pct"] for r in returns),
    }


def ledger(path, result):
    with path.open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["leg_id", "entry_utc", "exit_bar_end_utc", "side", "entry_fill", "exit_fill",
                      "btc", "initial_risk_distance", "entry_fee", "exit_fee", "funding_cashflow",
                      "net_usdt", "reason"])
        for t in result.trades:
            p = t.leg
            out.writerow([p.id, iso(p.opened), iso(t.close_time), "long" if p.side > 0 else "short",
                          f"{p.fill:.2f}", f"{t.price:.2f}", f"{p.qty:.12f}", f"{p.risk:.8f}",
                          f"{p.entry_fee:.8f}", f"{t.exit_fee:.8f}", f"{p.funding:.8f}",
                          f"{t.net:.8f}", t.reason])


def yearly(signals, result):
    ends = {iso(s.bar.t)[:4]: v for s, v in zip(signals, result.equity)}
    start = CAPITAL
    series = {}
    for year, value in ends.items():
        series[year] = 100 * (value / start - 1)
        start = value
    return series


def fmt(x):
    return f"{x:.2f}" if x is not None else "—"


def report(data):
    profiles = data["profiles"]
    lines = [
        f'# {data["market"]}',
        "",
        f'Historical simulation from {data["start_utc"][:10]} through 2026-12-27 UTC. '
        f'{data["bars"]:,} four-hour candles after warm-up. Initial capital 1,000 USDT.',
        "",
        "[Method and limitations](" + ("../../" if data["venue"] == "bingx" else "../")
        + "README.md#method) · [Market data hashes](data.json) · [Full metrics](summary.json) · [Daily equity](equity.csv)",
        "",
        "## Entry rules",
        "",
        "Select a profile for its trade ledger. Returns include fees, slippage and funding. "
        "Drawdown uses equity at every four-hour close, including open positions.",
        "",
        "| Profile | Trades | Win rate | Net USDT | Return | Max drawdown | Profit factor |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, record in profiles.items():
        m = record["metrics"]
        lines.append(f'| [{label}]({record["config"]["profile"]}.csv) | {m["trades"]} | '
                     f'{fmt(m["win_pct"])}% | {fmt(m["net_usdt"])} | {fmt(m["return_pct"])}% | '
                     f'{fmt(m["max_drawdown_pct"])}% | {fmt(m["profit_factor"])} |')
    lines += [
        "", "## Calendar returns", "",
        "Each period starts with the preceding close's equity and retains open positions. "
        "The first and last years follow the sample boundaries.", "",
        "| UTC year | Post | Author inputs | Strict |", "| --- | ---: | ---: | ---: |",
    ]
    for year in profiles["Post"]["calendar_pct"]:
        returns = " | ".join(fmt(p["calendar_pct"][year]) + "%" for p in profiles.values())
        lines.append(f"| {year} | {returns} |")
    lines += [
        "", "## Random entry timing", "",
        "Each control draws the same number of candidate bars per year and side from bars passing "
        "that profile's other filters. It removes the range and inside-bar requirements. "
        "Position limits can change the final trade count. The same costs and exits apply. "
        "The controls use the full year's candidate count "
        "and cannot establish an edge. Percentiles use nearest ranks.", "",
        "| Profile | Actual return | Control P5 | Median | P95 | Controls matching or beating actual |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for label, c in data["controls"].items():
        actual = profiles[label]["metrics"]["return_pct"]
        lines.append(f'| {label} | {fmt(actual)}% | {fmt(c["return_pct_p05"])}% | '
                     f'{fmt(c["return_pct_p50"])}% | {fmt(c["return_pct_p95"])}% | '
                     f'{c["at_least_actual"]} / {c["runs"]} |')
    lines += [
        "", "## Sensitivity", "",
        "Each run starts flat. Changes apply to Post unless the row names another profile. "
        "The longer price-only window excludes funding throughout because early coverage is incomplete.", "",
        "| Run | From UTC | Trades | Return | Max drawdown |",
        "| --- | --- | ---: | ---: | ---: |",
    ]
    for name, record in data["sensitivity"].items():
        r = record["metrics"]
        lines.append(f'| {name} | {record["start_utc"][:10]} | {r["trades"]} | '
                     f'{fmt(r["return_pct"])}% | {fmt(r["max_drawdown_pct"])}% |')
    lines += ["", "All figures are hypothetical. No live or Flusso paper orders were placed.", ""]
    return "\n".join(lines)


def build(venue):
    subdir = Path("bingx") if venue == "bingx" else Path(".")
    start = COMMON if venue == "bingx" else midnight("2020-01-01")
    folder = ROOT / "data" / subdir
    out = ROOT / "reports" / subdir
    source = json.loads((out / "data.json").read_text())
    check_hashes({n: (folder / n).read_bytes() for n in ("bars.csv", "funding.csv")}, source)
    signals, funding = load(folder, start, CUTOFF)
    data = {
        "venue": venue, "market": source["market"], "bars": len(signals),
        "start_utc": iso(start), "end_exclusive_utc": iso(CUTOFF),
        "profiles": {}, "controls": {}, "sensitivity": {},
    }
    equity = {}
    for label, cfg in PROFILES.items():
        result = run(signals, funding, cfg)
        metrics = stats(result)
        data["profiles"][label] = {
            "config": asdict(cfg), "metrics": metrics, "calendar_pct": yearly(signals, result),
        }
        ledger(out / f"{cfg.profile}.csv", result)
        equity[label] = result.equity
        if label != "Strict":
            data["controls"][label] = controls(signals, funding, cfg, metrics)
    with (out / "equity.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["utc_day", *PROFILES])
        for i, s in enumerate(signals):
            if (s.bar.t + BAR) % DAY == 0:
                writer.writerow([iso(s.bar.t)[:10], *(f"{v[i]:.8f}" for v in equity.values())])

    def scenario(label, cfg, bars=signals):
        data["sensitivity"][label] = {
            "start_utc": iso(bars[0].bar.t), "config": asdict(cfg),
            "metrics": stats(run(bars, funding, cfg)),
        }

    scenario("No funding", replace(BASE, use_funding=False))
    scenario("Double fees and slippage", replace(BASE, fee=0.001, slippage_ticks=6))
    scenario("2R limit enabled", replace(BASE, target=True))
    scenario("Trailing stop disabled", replace(BASE, trail=False))
    scenario("Exit losers from bar 35", replace(BASE, time_close=True))
    since_2023, since_2026 = midnight("2023-01-01"), midnight("2026-01-01")
    for label in ("Post", "Author inputs"):
        cfg = PROFILES[label]
        if start < since_2023:
            scenario(label + " · since 2023", cfg, [s for s in signals if s.bar.t >= since_2023])
        if start < COMMON:
            scenario(label + " · shared window", cfg, [s for s in signals if s.bar.t >= COMMON])
        scenario(label + " · 2026 only", cfg, [s for s in signals if s.bar.t >= since_2026])
    first = datetime.fromisoformat(source["bars.csv"]["first_utc"])
    full_start = int(first.timestamp()) * 1000 + 179 * BAR
    full, _ = load(folder, full_start, CUTOFF, funded=False)
    scenario("Longer price history, no funding", replace(BASE, use_funding=False), full)
    text = report(data)
    (out / "README.md").write_text(text, encoding="utf-8")
    # Pin numerical precision so platform-level float noise stays out of report diffs.
    clean = json.loads(json.dumps(data, allow_nan=False), parse_float=lambda v: round(float(v), 8))
    (out / "summary.json").write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--venue", choices=["binance", "bingx", "both"], default="binance")
    args = parser.parse_args()
    for market in ("binance", "bingx") if args.venue == "both" else (args.venue,):
        build(market)
