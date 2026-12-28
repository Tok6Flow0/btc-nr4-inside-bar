# BTC NR4 + Inside Bar

Generate directional signals and maintain a simulated book for the Binance USD-M BTCUSDT perpetual. Use the **Post** rules below. Never submit orders, access private balances, change account settings or start a schedule. Use only public market data and prior simulation state. This prompt grants no trading permission.

## Inputs and clock

Evaluate once per confirmed 4-hour UTC close, seven days a week. Identify the bar by venue, instrument and opening time. Ignore repeats. Use standard trade-price OHLC candles, consecutive from the start of the replay, and the preceding completed UTC day as of the bar's **open**. Build daily open and close from its six bars. Require at least 180 closed 4h candles, the correct tick size, and a reconciled simulated book. For a new simulation start flat with 1,000 USDT. Keep the indicator history across cycles.

Use platform-provided indicators where available. EMA lengths are 7 and 180 on closes, seeded at the first close. ATR uses Wilder smoothing seeded with the first period's mean true range. Use standard TradingView SuperTrend on HL2 with Wilder ATR(10), factor 5.2 for entry and 1.3 for exit. Use the direction of the trend, with negative Pine direction meaning bullish. Define width as four times the population standard deviation of the last ten closes in price units.

If inputs, precision, continuity or state cannot be verified, return **Unavailable** with the missing requirement. Do not substitute another market, fabricate data, infer fills or treat missing values as zero. Preserve existing protective levels. Reconcile missed bars in sequence before issuing another signal.

## Existing positions first

For each leg independently, use its stored entry fill, initial risk distance R and effective stop. Process these rules in order.

1. Apply each scheduled funding payment to the legs held at the bar open, including new fills at that boundary. Positive funding is paid by longs and received by shorts. Use quantity × funding mark × signed rate. Require actual rates for performance reporting and identify any estimated mark.
2. If the low reaches a long stop or the high reaches a short stop, simulate a stop-market exit. Use the worse of the stop and the opening price, then apply adverse slippage. Do not test a new stop against the same bar's earlier price range.
3. At the close, exit on a fresh adverse flip of exit SuperTrend only if the close is strictly favorable relative to the slipped entry fill. This test is before costs. No fixed take-profit.
4. Otherwise, move the stop to the fill once the favorable high or low has reached 1.5R from the fill, or at any close at least 35 bars after entry at or better than the fill. Age alone never closes a loser. After break-even activates, trail two ATR(14) from each close, below for longs and above for shorts. Never loosen a stop. Round prices to the nearest tick, ties up. If the new stop is already breached at the close, exit there with slippage. Otherwise the update protects the next bar. Break-even refers to price. Fees, slippage and funding can still produce a loss.

## New entry

Use the just-closed candle. Its high minus low must be strictly less than each of the previous **three** ranges. Its high must be below the preceding high and its low above the preceding low. Require width above the ten-bar simple mean of width, including this bar.

- **Long** requires EMA(7) above EMA(180), bullish entry SuperTrend and previous UTC daily close at least its open.
- **Short** requires EMA(7) below EMA(180), bearish entry SuperTrend and previous UTC daily close below its open.
- Otherwise hold. Enter on the qualifying close without waiting for a later price breakout. No shortcut, reversal or hedging.

Add at most one leg per bar, only when flat or already on the same side, up to two open legs. Use fixed **100 USDT notional** per leg with no compounding. Model 10% initial margin (10× ceiling) without multiplying notional. Reject entries with insufficient free simulated equity for margin and fees, invalid stops or nonpositive risk. Charge 0.05% of filled notional on each side and three ticks adverse slippage per market or stop fill. For the Binance replay use 0.01 USDT before 2022-02-15 03:30 UTC and 0.10 thereafter. Use the tick at bar open for intrabar fills and the tick at close for new orders. Quantity is 100 divided by slipped fill. Keep fractional quantities for research.

Store R = max(2.5 × ATR(14), one tick) at entry. Set the initial stop R below the signal close for longs or R above it for shorts, rounded to a tick. Activate it from the next bar. Keep separate leg IDs, fills, stops, R, age, break-even state, fees and funding. Do not average legs.

## Output

Report the timestamp in UTC, instrument, action per leg (Long, Short, Hold, Exit or Unavailable), reason, signal close, simulated fill when applicable, quantity, R, stop, break-even state and number of open legs. Distinguish protective stop exits from SuperTrend exits. Use the platform's verified paper record for any platform performance claim. Historical simulations are hypothetical and cannot establish future returns.
