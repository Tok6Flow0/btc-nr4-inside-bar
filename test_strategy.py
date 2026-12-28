"""Synthetic execution tests and checks against the published research ledgers."""

import csv
import json
import unittest
from dataclasses import replace
from pathlib import Path

from backtest import CUTOFF, PROFILES, controls, drawdown, stats
from strategy import (
    BAR, BINANCE_TICK_CHANGE, CAPITAL, Bar, Config, Leg, Signal, Supertrend,
    direction, indicators, load, midnight, run, tick, tick_size,
)

ROOT = Path(__file__).resolve().parent
T = midnight("2024-01-01")
FREE = Config(use_funding=False, fee=0, slippage_ticks=0)


def signal(i=0, o=100, h=101, low=99, c=100, **changes):
    b = Bar(T + i * BAR, o, h, low, c)
    return replace(Signal(b, 2, 1, 1, 0, 1, True, True, True, True), **changes)


def leg(side=1):
    return Leg(1, side, T, 100, 5, 100 - side * 5, 1, 0)


class IndicatorTests(unittest.TestCase):
    def test_warm_up_and_no_future_bar_effect(self):
        bars = [signal(i, c=100 + (i % 2)).bar for i in range(240)]
        self.assertEqual(list(indicators(bars[:179])), [])
        self.assertEqual(list(indicators(bars[:210])), list(indicators(bars))[:31])

    def test_previous_day_is_fixed_through_last_bar(self):
        bars = [signal(i).bar for i in range(187)]
        bars[179] = signal(179, c=99).bar
        values = list(indicators(bars))
        self.assertEqual([s.daily for s in values[1:7]], [-1] * 6)
        self.assertEqual(values[7].daily, 1)

    def test_strict_range_tie_and_inside(self):
        bars = [signal(i).bar for i in range(180)]
        bars[175] = signal(175, h=100.5, low=99.5).bar
        bars[-1] = signal(179, h=100.5, low=99.5).bar
        s, = indicators(bars)
        self.assertTrue(s.nr3 and s.inside)
        self.assertFalse(s.nr4)
        bars[-1] = signal(179, h=101, low=99.5).bar
        s, = indicators(bars)
        self.assertFalse(s.inside)

    def test_supertrend_band_and_flip(self):
        st = Supertrend(1)
        self.assertEqual(st.update(signal().bar, 100, 2), -1)
        self.assertEqual(st.update(signal(h=102, c=102).bar, 100, 2), -1)
        self.assertEqual(st.update(signal(h=105, c=104).bar, 102, 2), 1)
        self.assertEqual(st.update(signal(low=96, c=97).bar, 104, 2), -1)

    def test_profile_rules(self):
        self.assertEqual(direction(signal(), "post"), 1)
        self.assertEqual(direction(signal(wide=False), "post"), 0)
        self.assertEqual(direction(signal(wide=False), "strict"), 1)
        shortcut = signal(inside=False, wide=False, trend=-1, daily=-1)
        self.assertEqual(direction(shortcut, "author"), 1)
        self.assertEqual(direction(shortcut, "post"), 0)
        self.assertEqual(direction(replace(shortcut, nr4=False), "author"), 0)
        red = signal(ema=-1, trend=-1)
        self.assertEqual(direction(red, "author"), -1)
        self.assertEqual(direction(red, "post"), 0)
        self.assertEqual(direction(replace(red, daily=-1), "post"), -1)
        self.assertEqual(direction(replace(red, inside=False), "author"), 0)


class ExecutionTests(unittest.TestCase):
    def test_tick_change_and_rounding(self):
        self.assertEqual(tick_size(BINANCE_TICK_CHANGE - 1), 0.01)
        self.assertEqual(tick_size(BINANCE_TICK_CHANGE), 0.1)
        self.assertEqual(tick(100.05), 100.1)
        self.assertEqual(tick(100.005, 0.01), 100.01)

    def test_no_entry_bar_stop_and_boundary_funding(self):
        signals = [signal(0, low=80), signal(1), signal(2)]
        for side in (-1, 1):
            result = run(signals, {T: (0.1, 100), T + 2 * BAR: (0.01, 100)},
                         Config(), entries=[side, 0, 0])
            trade, = result.trades
            p = trade.leg
            self.assertEqual(trade.reason, "end")
            self.assertEqual(p.fill, 100 + side * 0.3)
            self.assertEqual(p.stop, 100 - side * 5)
            self.assertEqual(trade.price, 100 - side * 0.3)
            self.assertAlmostEqual(p.qty * p.fill, 100)
            self.assertAlmostEqual(p.funding, -side * p.qty)
            self.assertAlmostEqual(p.entry_fee, 0.05)
            self.assertAlmostEqual(trade.exit_fee, p.qty * trade.price * 0.0005)
            self.assertAlmostEqual(result.equity[-1], CAPITAL + trade.net)

    def test_gap_through_stop_and_ambiguous_target(self):
        self.assertEqual(leg().exit(signal(o=92, low=90), Config()), ("stop", 91.7))
        self.assertEqual(leg(-1).exit(signal(o=110, h=112), Config()), ("stop", 110.3))
        cfg = replace(FREE, target=True)
        self.assertEqual(leg().exit(signal(h=112, low=94), cfg), ("stop", 95))
        self.assertEqual(leg(-1).exit(signal(low=87), cfg), ("target", 90))

    def test_flip_must_be_adverse_and_profitable(self):
        self.assertIsNone(leg().exit(signal(flip=-1), FREE))
        self.assertIsNone(leg().exit(signal(c=101, flip=1), FREE))
        self.assertEqual(leg().exit(signal(c=101, flip=-1), FREE), ("supertrend", 101))
        self.assertEqual(leg(-1).exit(signal(c=99, flip=1), FREE), ("supertrend", 99))

    def test_ratchet_only_applies_forward(self):
        p = leg()
        self.assertIsNone(p.exit(signal(h=109, low=96, c=108), FREE))
        self.assertTrue(p.be)
        self.assertEqual(p.stop, 104)
        self.assertIsNone(p.exit(signal(1, 107, 108, 105, 106), FREE))
        self.assertEqual(p.stop, 104)
        self.assertEqual(p.exit(signal(2, 106, 107, 102, 103), FREE), ("trail", 104))
        self.assertEqual(leg(-1).exit(signal(low=92, c=101), FREE), ("stop_at_close", 101))

    def test_time_break_even_is_conditional(self):
        p = leg()
        self.assertIsNone(p.exit(signal(33, c=101), FREE))
        self.assertFalse(p.be)
        self.assertIsNone(p.exit(signal(34, c=99), FREE))
        self.assertFalse(p.be)
        self.assertIsNone(p.exit(signal(35, c=101), FREE))
        self.assertEqual(p.stop, 100)
        self.assertEqual(leg().exit(signal(34, c=99), replace(FREE, time_close=True)), ("time", 99))

    def test_two_independent_stops_no_hedge_and_no_last_bar_entry(self):
        bars = [signal(), signal(1, h=104, c=103), signal(2, c=100),
                signal(3, low=97), signal(4), signal(5)]
        r = run(bars, {}, FREE, entries=[1, 1, 1, -1, -1, 1])
        self.assertEqual(r.peak_legs, 2)
        self.assertEqual([(t.leg.id, t.price, t.reason) for t in r.trades],
                         [(2, 98, "stop"), (1, 100, "end")])

    def test_random_control_is_repeatable_and_preserves_gates(self):
        signals = [signal(i, inside=i % 3 == 0) for i in range(20)]
        actual = stats(run(signals, {}, FREE))
        a = controls(signals, {}, FREE, actual, runs=5)
        self.assertEqual(a, controls(signals, {}, FREE, actual, runs=5))
        self.assertEqual(a["candidates"], 7)

    def test_drawdown_includes_initial_equity(self):
        self.assertAlmostEqual(drawdown([900, 1100, 1050]), -10)


class PublicationTests(unittest.TestCase):
    def test_community_prompt(self):
        m = json.loads((ROOT / "flusso.json").read_text())
        self.assertEqual((m["schema"], m["kind"]), ("flusso.strategy/v1", "prompt"))
        self.assertEqual(m["venues"]["trades"], [])
        self.assertEqual(len(m["evidence"]), 2)
        for record in m["evidence"]:
            self.assertEqual(record["mode"], "signal")
            self.assertNotIn("attestation", record)
            self.assertTrue(record["trades"].startswith("backtests/"))
        self.assertTrue(0 < (ROOT / m["prompt"]).stat().st_size <= 96 * 1024)
        flow = json.loads((ROOT / m["flow"]).read_text())
        self.assertEqual(flow["schemaVersion"], "flusso.strategy_flow.v2")

    def test_ledgers_and_equity_reconcile(self):
        for d in (ROOT / "reports", ROOT / "reports/bingx"):
            data = json.loads((d / "summary.json").read_text())
            with (d / "equity.csv").open() as f:
                last = list(csv.DictReader(f))[-1]
            for label, cfg in PROFILES.items():
                with self.subTest(venue=d.name, profile=label):
                    with (d / f"{cfg.profile}.csv").open() as f:
                        rows = list(csv.DictReader(f))
                    metrics = data["profiles"][label]["metrics"]
                    self.assertEqual(len(rows), metrics["trades"])
                    total = 0
                    for row in rows:
                        side = 1 if row["side"] == "long" else -1
                        price = float(row["entry_fill"])
                        qty = 100 / price
                        raw = side * qty * (float(row["exit_fill"]) - price)
                        net = raw + float(row["funding_cashflow"]) - float(row["entry_fee"]) - float(row["exit_fee"])
                        self.assertAlmostEqual(net, float(row["net_usdt"]), places=7)
                        total += net
                    self.assertAlmostEqual(total, metrics["net_usdt"], places=5)
                    self.assertAlmostEqual(total + CAPITAL, float(last[label]), places=5)

    def test_replay_if_local_data_present(self):
        replayed = 0
        for subdir in (Path("."), Path("bingx")):
            d = ROOT / "data" / subdir
            if not (d / "bars.csv").exists():
                continue
            data = json.loads((ROOT / "reports" / subdir / "summary.json").read_text())
            signals, funding = load(d, midnight(data["start_utc"][:10]), CUTOFF)
            for name, cfg in PROFILES.items():
                actual = stats(run(signals, funding, cfg))
                expected = data["profiles"][name]["metrics"]
                self.assertEqual(actual["exit_counts"], expected["exit_counts"])
                self.assertAlmostEqual(actual["net_usdt"], expected["net_usdt"], places=6)
                replayed += 1
        if not replayed:
            self.skipTest("Download local data to test full replays")


if __name__ == "__main__":
    unittest.main()
