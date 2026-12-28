"""Offline data checks using synthetic pages."""

import json
import unittest
from unittest.mock import patch

import download as d


class MarketDataTests(unittest.TestCase):
    def setUp(self):
        self.candle = [0, "100", "102", "99", "101", "42", d.BAR - 1]

    def test_pagination_excludes_end(self):
        end = d.SINCE + 1001 * d.BAR
        with patch.object(d, "fetch", return_value=b"[]") as get:
            list(d.history("klines", end))
        first, second = [call.args[0] for call in get.call_args_list]
        self.assertIn(f"endTime={end - d.BAR - 1}&", first)
        self.assertIn(f"startTime={end - d.BAR}&endTime={end - 1}&", second)

    def test_prices_must_be_finite_and_consistent(self):
        self.assertEqual(list(d.checked_candles([self.candle], 0, d.BAR)), [self.candle[:6]])
        for i, value in [(1, "103"), (3, "0"), (4, "NaN"), (5, "0"), (6, d.BAR)]:
            row = self.candle.copy()
            row[i] = value
            with self.subTest(i=i), self.assertRaises(ValueError):
                list(d.checked_candles([row], 0, d.BAR))

    def test_no_missing_duplicate_or_extra_bars(self):
        for rows in [[], [self.candle], [self.candle] * 2]:
            with self.assertRaises(ValueError):
                list(d.checked_candles(rows, 0, 2 * d.BAR))
        with self.assertRaises(ValueError):
            list(d.checked_candles([self.candle], 0, 0))

    @staticmethod
    def rate(ts, mark=""):
        return {"symbol": "BTCUSDT", "fundingTime": ts, "fundingRate": "-0.0001", "markPrice": mark}

    def test_funding_cutoff_lag_and_price_source(self):
        t = d.USABLE_FROM
        s = d.INTERVAL
        rows = [self.rate(t - s), self.rate(t + 47), self.rate(t + s, "105")]
        with patch.object(d, "FIRST_RATE", t - s):
            events = list(d.checked_funding(rows, {t: "102", t + s: "106"}, t + 2 * s))
        self.assertEqual(events, [(t, "-0.0001", "102", False), (t + s, "-0.0001", "105", True)])

    def test_no_missing_prices_or_out_of_order_funding(self):
        t = d.USABLE_FROM
        with patch.object(d, "FIRST_RATE", t):
            for rows in [[], [self.rate(t)], [self.rate(t, "0")], [self.rate(t + 1000, "1")],
                         [self.rate(t, "1"), self.rate(t, "1")]]:
                with self.assertRaises(ValueError):
                    list(d.checked_funding(rows, {}, t + d.INTERVAL))

    def test_volume_reconciliation(self):
        hours = [[i * d.BAR // 4, "", "", "", "", "10.5"] for i in range(4)]
        with patch.object(d, "fetch", return_value=json.dumps(hours)):
            d.check_volume(self.candle)
            self.candle[5] = "42.1"
            with self.assertRaises(ValueError):
                d.check_volume(self.candle)

    def test_csv_hashes_include_the_header_and_line_ends(self):
        payload, summary = d.encode_csv(["t", "x"], [(0, "100.00")])
        self.assertEqual(payload, b"t,x\n0,100.00\n")
        d.check_hashes({"test": payload}, {"test": summary})
        with self.assertRaises(ValueError):
            d.check_hashes({"test": payload.rstrip()}, {"test": summary})


if __name__ == "__main__":
    unittest.main()
