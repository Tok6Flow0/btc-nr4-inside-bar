# BTCUSDT perpetual data

The [dataset manifest](reports/data.json) pins the CSV hashes, row counts and coverage used in the published run. Fetch the data from the [Binance USDⓈ-M Futures public API](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/market-data) with Python 3.11 or newer. No API key or third-party package is required. Access depends on local availability.

```sh
python3 download.py
python3 download.py --check
python3 download.py --verify-archives
```

The first command downloads the history and checks both hashes before writing the CSVs. The second repeats the hash check offline. The third also checks published monthly trade-price archives. The files stay local under `data/`, including raw responses in `data/cache/` and a run summary in `data/data.json`. To repeat a fresh download, move the cache aside first.

## Coverage and units

All times are UTC. The exclusive cutoff is 2026-12-28 00:00. The last candle opened at 20:00 on December 27. The funding event at midnight on December 28 falls outside this sample.

| Source under `/fapi/v1/` | First record | Interval | Records |
| --- | --- | ---: | ---: |
| `klines` | 2019-09-08 16:00 | 4h | 16,004 |
| `fundingRate` | 2019-09-10 08:00 | 8h | 7,997 |
| `markPriceKlines` | 2019-12-23 08:00 | 4h | 15,370 |

- `bars.csv` contains the open time in Unix milliseconds, open, high, low, close in USDT per BTC, and volume in BTC. The first UTC day is partial.
- `funding.csv` contains the scheduled time in Unix milliseconds, signed rate as a fraction, and funding mark in USDT per BTC. A positive rate costs a long position. Binance recorded delays up to 47 ms in this sample. The downloader accepts only timestamps within the first second of the scheduled interval.
- The earliest mark candle contains only 117 observations. The first 313 rates remain in the raw cache because they lack a reliable boundary mark. The 7,684 usable events start on 2019-12-23 at 16:00. Use the early candles for indicator history only.
- Of these events, 3,461 have a settlement mark in the funding response, starting on 2023-10-31 at 08:00. For the 4,223 earlier events, the opening mark of the four-hour candle at the funding boundary estimates the settlement mark. Funding amounts for that period are approximate.

## Validation

The downloader checks each interval for duplicates, gaps, unexpected timestamps and invalid prices. It rejects missing funding marks during the usable period. No price or rate is forward-filled.

The [Binance Vision](https://github.com/binance/binance-public-data) check verified SHA-256 checksums for 83 monthly archives from January 2020 through November 2026. Timestamps and OHLC prices matched all 15,156 corresponding REST candles. Four volume fields differed on March 27–28, 2024 and January 14, 2025. In each case, summing four hourly REST volumes reproduced the four-hour REST value used in the CSV.

For a separate experiment, `python3 download.py --end YYYY-MM-DD` replaces the local CSVs through the day before that UTC date. The downloader still checks continuity, but only the published cutoff has pinned hashes. Running `python3 download.py` restores the published sample. If Binance revises historical data, review any hash mismatch before comparing results.
