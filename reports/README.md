# Binance USD-M BTCUSDT perpetual

Historical simulation from 2020-01-01 through 2026-12-27 UTC. 15,318 four-hour candles after warm-up. Initial capital 1,000 USDT.

[Method and limitations](../README.md#method) · [Market data hashes](data.json) · [Full metrics](summary.json) · [Daily equity](equity.csv)

## Entry rules

Select a profile for its trade ledger. Returns include fees, slippage and funding. Drawdown uses equity at every four-hour close, including open positions.

| Profile | Trades | Win rate | Net USDT | Return | Max drawdown | Profit factor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Post](post.csv) | 370 | 51.08% | 251.05 | 25.10% | -5.84% | 1.35 |
| [Author inputs](author.csv) | 873 | 53.15% | 522.72 | 52.27% | -9.19% | 1.33 |
| [Strict](strict.csv) | 558 | 50.54% | 281.94 | 28.19% | -8.62% | 1.25 |

## Calendar returns

Each period starts with the preceding close's equity and retains open positions. The first and last years follow the sample boundaries.

| UTC year | Post | Author inputs | Strict |
| --- | ---: | ---: | ---: |
| 2020 | 4.49% | 22.18% | 5.94% |
| 2021 | 2.69% | 9.90% | 2.43% |
| 2022 | 3.84% | -7.28% | -1.61% |
| 2023 | 1.22% | 6.56% | 4.41% |
| 2024 | 4.98% | 6.15% | 5.43% |
| 2025 | 1.24% | -0.17% | 0.49% |
| 2026 | 4.37% | 8.31% | 8.54% |

## Random entry timing

Each control draws the same number of candidate bars per year and side from bars passing that profile's other filters. It removes the range and inside-bar requirements. Position limits can change the final trade count. The same costs and exits apply. The controls use the full year's candidate count and cannot establish an edge. Percentiles use nearest ranks.

| Profile | Actual return | Control P5 | Median | P95 | Controls matching or beating actual |
| --- | ---: | ---: | ---: | ---: | ---: |
| Post | 25.10% | 9.39% | 23.19% | 38.16% | 78 / 200 |
| Author inputs | 52.27% | 38.06% | 50.98% | 65.95% | 86 / 200 |

## Sensitivity

Each run starts flat. Changes apply to Post unless the row names another profile. The longer price-only window excludes funding throughout because early coverage is incomplete.

| Run | From UTC | Trades | Return | Max drawdown |
| --- | --- | ---: | ---: | ---: |
| No funding | 2020-01-01 | 370 | 28.12% | -5.44% |
| Double fees and slippage | 2020-01-01 | 370 | 21.35% | -6.69% |
| 2R limit enabled | 2020-01-01 | 403 | 11.19% | -6.56% |
| Trailing stop disabled | 2020-01-01 | 367 | 26.56% | -6.17% |
| Exit losers from bar 35 | 2020-01-01 | 375 | 24.82% | -6.17% |
| Post · since 2023 | 2023-01-01 | 217 | 13.69% | -5.55% |
| Post · shared window | 2023-03-24 | 201 | 10.65% | -4.28% |
| Post · 2026 only | 2026-01-01 | 53 | 5.34% | -2.64% |
| Author inputs · since 2023 | 2023-01-01 | 498 | 27.94% | -7.45% |
| Author inputs · shared window | 2023-03-24 | 468 | 22.76% | -7.80% |
| Author inputs · 2026 only | 2026-01-01 | 132 | 12.25% | -3.53% |
| Longer price history, no funding | 2019-10-08 | 379 | 26.81% | -5.50% |

All figures are hypothetical. No live or Flusso paper orders were placed.
