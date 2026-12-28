# BTC NR4 + Inside Bar

A free, rules-based [Flusso Community](https://flusso.stream/community?repo=Tok6Flow0%2Fbtc-nr4-inside-bar) prompt for BTCUSDT perpetuals on the four-hour chart.

[Read the strategy](STRATEGY.md) · [Flusso manifest](flusso.json) · [Signal flow](flow.json) · [MIT license](LICENSE)

A candle must fit inside its predecessor and have a smaller range than each of the last three. The setup enters at that close if daily bias, trend and Bollinger width agree. Each simulated leg has its own stop. A profitable SuperTrend reversal can close one leg while the other stays open.

## Use in Flusso

Open **Community → Prompts**, search for **BTC NR4 + Inside Bar** and open the listing. Inspect the flow and fork the prompt into a draft. Check data and indicator availability before simulation. The prompt uses public Binance data only, grants no trading authority and does not start a schedule. You can also read the complete rules directly in [STRATEGY.md](STRATEGY.md).

## Origin

This is an independent implementation of Toby Crabel's range contraction concept as adapted by [GoodMorning on TradingView](https://www.tradingview.com/script/6lJHnZvc-Toby-Crabel-NR4-IB-Close-Entry/) and shared by [u/Flimsy-Chair659 on r/pinescript](https://www.reddit.com/r/pinescript/comments/1yuu0h5/opensource_strategy_toby_crabel_nr4_inside_bar/). The author's follow-up clarifies the profit-only exit and break-even defaults. The prompt follows the stricter reading of the post. The original script has a separate long shortcut.

The MIT license covers the original work in this repository. The linked publications and third-party data retain their own terms. This is a research simulation. Losses can exceed a modeled stop, and historical results do not predict future returns.
