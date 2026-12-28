# BTC NR4 + Inside Bar

**[Backtest data](backtests/README.md)** · [Download results ZIP](https://github.com/Tok6Flow0/btc-nr4-inside-bar/releases/download/v1.1.0/backtest-data.zip) · [Monthly P&L](backtests/monthly.csv) · [All scenarios](backtests/scenarios.csv)

The default simulations contain **567 closed trades** across 2 separate samples. Flusso lists these as self-reported historical signals. These runs have no signed paper or live execution record.

A free [Flusso Community prompt](https://flusso.stream/community?repo=Tok6Flow0%2Fbtc-nr4-inside-bar) for BTCUSDT perpetuals, with a [Pine v6 strategy](nr4.pine) and a [Python simulator](strategy.py). The strategy enters at the close of a narrow four-hour candle. It does not wait for the next candle to break the range.

[Strategy prompt](STRATEGY.md) · [Binance results](reports/README.md) · [BingX results](reports/bingx/README.md) · [MIT license](LICENSE)

## Results

The default **Post** rules use a strict inside bar, daily bias, EMA alignment, SuperTrend and Bollinger width. These are cumulative historical simulations through **December 27, 2026 UTC**. Each starts flat with 1,000 USDT and includes fees, slippage and funding.

| Venue | First day | Trades | Net USDT | Return | Max drawdown | Profit factor |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| [Binance](reports/post.csv) | 2020-01-01 | 370 | +251.05 | +25.10% | −5.84% | 1.35 |
| [BingX](reports/bingx/post.csv) | 2023-03-24 | 197 | +69.68 | +6.97% | −4.89% | 1.21 |

**Does the setup help?** The evidence is mixed. On Binance, 78 of 200 randomized entry schedules matched or beat Post. On BingX, 154 of 200 did. These controls keep the other filters, trade management and candidate counts by year and direction. The sample does not establish that NR4 and inside-bar timing add a reliable edge.

On the **same dates** from March 24, 2023, Post returned **10.65% on Binance** and **6.97% on BingX**. The more permissive Author inputs profile returned **22.76%** and **24.42%**, respectively. The reports include each profile's trades, daily equity, annual returns and sensitivity to changes in execution costs and exits.

## Use in Flusso

Open [BTC NR4 + Inside Bar](https://flusso.stream/community?repo=Tok6Flow0%2Fbtc-nr4-inside-bar) in **Community → Prompts**. Review the flow and fork the prompt into a draft. Confirm indicator and market data availability before simulation. The [manifest](flusso.json) points to a [standalone prompt](STRATEGY.md) and a [flow chart](flow.json). It declares Binance market reads and no trading venues.

This listing is a **Prompt**. A Flusso **Paper tested** badge requires a signed paper trade record. The backtests here are independent research. Downloading or forking the strategy grants no trading permission and starts no schedule.

## Which rules?

The [December 27 Reddit post and author follow-up](https://www.reddit.com/r/pinescript/comments/1yuu0h5/opensource_strategy_toby_crabel_nr4_inside_bar/) and [GoodMorning's open Pine script](https://www.tradingview.com/script/6lJHnZvc-Toby-Crabel-NR4-IB-Close-Entry/) differ in several places. The Python and Pine companions expose three named profiles so those choices are testable. The Flusso prompt uses Post.

| Entry rule | Post | Author inputs | Strict |
| --- | --- | --- | --- |
| Range smaller than each of the prior | 3 bars | 4 bars | 3 bars |
| Strictly inside preceding bar | Both sides | Shorts only | Both sides |
| EMA 7 vs 180 | Both sides | Both sides | Both sides |
| Entry SuperTrend 5.2 / 10 | Both sides | Shorts only | Both sides |
| Previous completed UTC day | Both sides | Neither side | Both sides |
| Bollinger width above its mean | Required | No gate | No gate |

**Post** interprets NR4 as the narrowest of four including the current bar. The previous daily candle is fixed as of the signal bar's open. A doji counts with bullish days. Width is four times the ten-close population standard deviation, compared with its ten-bar simple moving average. This is an explicit adaptation of the post's width filter.

**Author inputs** uses the Pine input defaults for entries. The enabled long shortcut admits a narrow range whenever EMA 7 exceeds EMA 180. Shorts require bearish EMA and SuperTrend alignment. The source uses width for chart markers. The saved BingX chart instead shows a 3-period fast EMA, a 5.0 entry SuperTrend factor and 200 USDT cash orders, with ratio break-even and trailing disabled. All three runs keep the post's fixed sizing and costs and share the same exit engine. The simulator protects the first bar after entry, manages each leg by ID and suppresses automatic reversals. These execution choices can differ from the original TradingView backtest. **Strict** isolates the impact of omitting width from Post.

## Method

- **Exposure.** Each entry is 100 USDT of notional, with fractional BTC, no compounding and at most two independent same-direction legs. The 10× setting requires 10% initial margin. Each leg uses 10 USDT of margin at entry. Opposing signals cannot reverse an open book.
- **Execution.** Assess completed standard UTC bars, with at least 180 observations before entry. Simulate one new fill at most per close after managing existing legs. Charge 0.05% per side and three adverse ticks per market or stop fill. Binance [changed its tick](https://www.binance.com/en/support/announcement/detail/81e6795b0bae49828cbd52479094a987) from 0.01 to 0.10 USDT on February 15, 2022 at 03:30 UTC. Intrabar stops use the opening tick size and close fills use the closing tick size. BingX uses 0.10 throughout this sample.
- **Protection.** Initial risk is 2.5 × ATR(14) from the signal close, effective on the next bar. A stop already in force takes priority and fills at the worse of open or stop before slippage. Only a fresh opposing SuperTrend 1.3 / 10 flip at a gross profit triggers the trend exit.
- **Break-even.** A favorable excursion of 1.5R from the fill, or a favorable or flat close from bar 35 onward, moves the stop to entry. Trail by two ATR from the close without loosening. An already breached update exits at the close. New levels cannot fill retrospectively. The 2R target and automatic time exit for losers are off. The optional target simulation fills at the limit and assumes the stop wins an ambiguous bar.
- **Funding.** At a settlement boundary, include positions open after the preceding close's fills. Longs pay positive rates. Earlier Binance settlement marks use contemporaneous mark-price opens. BingX has a historical funding gap, so the funded replay starts after it. Separate runs cover the longer price histories without funding.
- **Accounting.** Force close at the last close and suppress new entries there. Ledger exit times are bar ends. Drawdown is the largest peak-to-trough decline in four-hour closing equity, including unrealized P&L. Profit factor divides net gains on winning legs by absolute net losses. Calendar returns carry positions across year boundaries. Standalone windows restart flat. Random controls use seeds 0–199 and sample eligible candidates without replacement before enforcing position limits.
- **Limitations.** Same-close execution assumes a fill near the observed close. Four-hour candles hide the path within a bar. No order book, latency, minimum lot, liquidation, maintenance margin or queue model is included. Actual fills, intrabar drawdowns and funding can differ. Both markets track BTC, and the historical periods overlap. No period was reserved as an untouched forward test.

## Reproduce

Use Python 3.11 or newer with the standard library. No exchange account or API key is needed. From a fresh clone, run the following commands.

```sh
python3 download.py
python3 download_bingx.py
python3 backtest.py --venue both
python3 -m unittest -v
```

For one venue, run its downloader and select `--venue binance` or `--venue bingx`. The downloaders and report runner verify the pinned CSV hashes. The backtest regenerates the tracked reports. The tests can check the published ledgers offline and replay each downloaded dataset.

[Binance data notes](DATA.md) and [BingX data notes](BINGX.md) document coverage, source revisions and verification. Market data stays in the ignored `data/` directory. The repository distributes downloaders, checksums and simulation outputs. Public API access depends on location and availability.

### TradingView

Open a standard BTCUSDT perpetual 4h chart, paste [nr4.pine](nr4.pine) into Pine Editor and add the strategy. Select a profile and UTC window. For the BingX comparison set the start to March 24, 2023. The end is exclusive at December 28, 2026 00:00 UTC. Change it to test later periods.

The Python ledger is the reference for the reports. Pine uses the chart's tick, history, contract rounding and broker emulator. It omits funding and may count a pending close against the two-leg limit. Small orders can round to zero. The Pine file passed a local syntax check. Execution in TradingView remains unverified.

## Credits and license

Toby Crabel developed the narrow-range concept. [GoodMorning](https://www.tradingview.com/u/GoodMorning/) published the reference adaptation. [u/Flimsy-Chair659](https://www.reddit.com/r/pinescript/comments/1yuu0h5/opensource_strategy_toby_crabel_nr4_inside_bar/) shared the settings and clarified the exit defaults.

This repository contains an independent implementation. The [MIT license](LICENSE) covers its original code and documentation. The linked publications and third-party data retain their own terms. Historical simulations are hypothetical and cannot predict future returns.
