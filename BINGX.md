# BingX BTC-USDT perpetual data

The [original TradingView chart](https://www.tradingview.com/script/6lJHnZvc-Toby-Crabel-NR4-IB-Close-Entry/) uses `BINGX:BTCUSDT.P`. This sample uses the [BingX public market data API](https://developers.bingx.com/api-docs/?id=changelog&view=docs) for that contract. Both series end just before 2026-12-28 00:00 UTC.

| Local file | Public endpoint | First observation (UTC) | Rows |
| --- | --- | --- | ---: |
| `data/bingx/bars.csv` | [4h candles](https://open-api.bingx.com/openApi/swap/v3/quote/klines?symbol=BTC-USDT&interval=4h&timeZone=0&limit=2) | 2022-11-18 16:00 | 9,002 |
| `data/bingx/funding.csv` | [Settled funding and mark price](https://open-api.bingx.com/openApi/swap/v2/quote/fundingRate?symbol=BTC-USDT&limit=2) | 2023-03-23 08:00 | 4,127 |

Timestamps are UTC Unix milliseconds. Bar timestamps mark the open. Funding rows contain the settlement timestamp, signed rate as a fraction and the exchange's corresponding mark price. Positive funding means longs pay shorts. Each series is continuous within its stated window.

The API returned no earlier 4h bars during collection. Earlier funding records were incomplete. We could not retrieve 15 scheduled settlements between 2023-03-18 08:00 and 2023-03-23 00:00 UTC inclusive. The funded test begins on the first full UTC day after the gap, 2023-03-24. Earlier prices warm up the indicators. No missing funding rate is treated as zero.

## Reproduction

Run from the repository root. No credentials or third-party packages are required.

```sh
python3 download_bingx.py
python3 download_bingx.py --check
```

The first command downloads the pinned sample. The second checks existing files offline. Raw market data stays local. [The manifest](reports/bingx/data.json) contains SHA-256 checksums for the two CSVs and each page, keyed by first timestamp. Each page hash covers the normalized CSV header and rows in ascending order, with LF line endings.

BingX sometimes returns incomplete history or different marks and rates for overlapping queries. For example, the 2025-04-18 16:00 UTC settlement appeared as both 0.0000526 and 0.0000528. The pinned full page contains 0.0000528. The downloader splits the funding requests on 2025-03-01, within the overlap of older and newer responses. It retries incomplete or changed pages up to 32 total attempts per page. If the exchange stops returning the pinned records, the download fails before replacing existing CSVs. Keep verified local copies for repeat runs.
