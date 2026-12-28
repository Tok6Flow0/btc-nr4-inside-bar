"""Offline tests for the BingX sample downloader."""

import unittest
from unittest.mock import patch

import download_bingx as bx


class BingXTests(unittest.TestCase):
    def setUp(self):
        self.times = range(0, 4 * bx.BAR, 2 * bx.BAR)
        self.rates = [
            dict(symbol="BTC-USDT", fundingTime=t, fundingRate="-0.000100", markPrice="56789.0")
            for t in reversed(self.times)
        ]

    def test_sample_boundaries_and_cadence(self):
        for name, start, step in [("bars.csv", bx.FIRST_BAR, bx.BAR),
                                  ("funding.csv", bx.FIRST_RATE, 2 * bx.BAR)]:
            times = [t for label, page in bx.pages() if label == name for t in page]
            self.assertEqual(times, list(range(start, bx.END, step)))

    def test_normalized_rates(self):
        rows = bx.normalize("funding.csv", self.times, self.rates)
        self.assertEqual(rows, [(t, "-0.0001", "56789") for t in self.times])

    def test_invalid_settlements_rejected(self):
        for change in ({"symbol": "ETH-USDT"}, {"fundingTime": 0},
                       {"markPrice": "0"}, {"fundingRate": "NaN"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bx.normalize("funding.csv", self.times, [self.rates[0] | change, self.rates[1]])

    def test_invalid_ohlcv_rejected(self):
        bar = dict(time=0, open="120", high="122", low="119", close="121", volume="1.5")
        rows = bx.normalize("bars.csv", range(1), [bar])
        self.assertEqual(rows, [(0, "120", "122", "119", "121", "1.5")])
        for change in ({"high": "119"}, {"volume": "0"}, {"close": "Infinity"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                bx.normalize("bars.csv", range(1), [bar | change])

    @patch("download_bingx.time.sleep")
    @patch("download_bingx.fetch")
    def test_retry_missing_or_revised_page(self, fetch, _sleep):
        name = "funding.csv"
        rows = bx.normalize(name, self.times, self.rates)
        expected = bx.encode_csv(bx.HEADERS[name], rows)[1]["sha256"]
        revised = [self.rates[0] | {"markPrice": "56788.9"}, self.rates[1]]
        fetch.side_effect = [[], self.rates[:1], revised, self.rates]
        self.assertEqual(bx.get_page((name, self.times, expected), 4), (name, rows, expected))
        self.assertEqual(fetch.call_count, 4)
        fetch.side_effect = [revised]
        with self.assertRaisesRegex(RuntimeError, "checksum"):
            bx.get_page((name, self.times, expected), 1)


if __name__ == "__main__":
    unittest.main()
