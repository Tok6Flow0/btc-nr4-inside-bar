# BingX BTC-USDT perpetual

Historical simulation from 2023-03-24 through 2026-12-27 UTC. 8,250 four-hour candles after warm-up. Initial capital 1,000 USDT.

[Method and limitations](../../README.md#method) · [Market data hashes](data.json) · [Full metrics](summary.json) · [Daily equity](equity.csv)

## Entry rules

Select a profile for its trade ledger. Returns include fees, slippage and funding. Drawdown uses equity at every four-hour close, including open positions.

| Profile | Trades | Win rate | Net USDT | Return | Max drawdown | Profit factor |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Post](post.csv) | 197 | 52.28% | 69.68 | 6.97% | -4.89% | 1.21 |
| [Author inputs](author.csv) | 473 | 52.01% | 244.20 | 24.42% | -6.68% | 1.34 |
| [Strict](strict.csv) | 301 | 52.16% | 190.49 | 19.05% | -7.64% | 1.38 |

## Calendar returns

Each period starts with the preceding close's equity and retains open positions. The first and last years follow the sample boundaries.

| UTC year | Post | Author inputs | Strict |
| --- | ---: | ---: | ---: |
| 2023 | -1.71% | 2.57% | 2.35% |
| 2024 | 3.69% | 10.49% | 3.75% |
| 2025 | 2.59% | 0.34% | 1.96% |
| 2026 | 2.31% | 9.41% | 9.97% |

## Random entry timing

Each control draws the same number of candidate bars per year and side from bars passing that profile's other filters. It removes the range and inside-bar requirements. Position limits can change the final trade count. The same costs and exits apply. The controls use the full year's candidate count and cannot establish an edge. Percentiles use nearest ranks.

| Profile | Actual return | Control P5 | Median | P95 | Controls matching or beating actual |
| --- | ---: | ---: | ---: | ---: | ---: |
| Post | 6.97% | 0.97% | 10.78% | 18.19% | 154 / 200 |
| Author inputs | 24.42% | 6.19% | 16.66% | 24.57% | 13 / 200 |

## Sensitivity

Each run starts flat. Changes apply to Post unless the row names another profile. The longer price-only window excludes funding throughout because early coverage is incomplete.

| Run | From UTC | Trades | Return | Max drawdown |
| --- | --- | ---: | ---: | ---: |
| No funding | 2023-03-24 | 197 | 7.05% | -4.78% |
| Double fees and slippage | 2023-03-24 | 197 | 4.98% | -5.27% |
| 2R limit enabled | 2023-03-24 | 207 | 3.50% | -3.22% |
| Trailing stop disabled | 2023-03-24 | 197 | 6.73% | -4.79% |
| Exit losers from bar 35 | 2023-03-24 | 199 | 6.58% | -4.92% |
| Post · 2026 only | 2026-01-01 | 51 | 2.52% | -3.37% |
| Author inputs · 2026 only | 2026-01-01 | 130 | 11.27% | -3.69% |
| Longer price history, no funding | 2022-12-18 | 217 | 11.88% | -4.57% |

All figures are hypothetical. No live or Flusso paper orders were placed.
