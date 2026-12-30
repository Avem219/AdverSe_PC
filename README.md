# AdverSe — Adaptive Autonomous Trading System

Autonomous trading system for Exness MetaTrader 5.
Scans Gold and major forex markets, scores each market,
selects the best opportunity, manages risk, executes trades.

## Stage A: PC Version (current)
File: `pc/AdverSe_PC.mq5`

### Modes
- LAB_DEMO: demo account, trades every qualifying market/strategy.
  Purpose: collect data, find which strategy actually wins.
- LIVE_REAL: real account, trades only the single best market.
  Max 3 open trades, 0.25% risk per trade.

### Markets scanned
XAUUSD, GBPUSD, EURUSD, USDJPY, GBPJPY
If Exness symbols have a suffix, edit SymbolsList to match
Market Watch exactly or EA will not trade.

### Strategies
1. TrendPullback — EMA50/EMA200 trend + RSI pullback zone
2. Breakout — trend + close beyond previous high/low
3. RSIReversal — RSI below 28 buy, above 72 sell

Market score 0-100. Minimum score to trade: 65.
Trade comment shows strategy and score: AdverSe|Breakout|80

### Risk rules (LIVE)
- Risk per trade: 0.25%
- Daily loss limit: 1% — no new trades after hit
- Weekly loss limit: 3%
- Max drawdown: 8% — emergency stop, closes all AdverSe trades
- Margin limit: 20% of equity
- Every trade has stop loss (1.5 x ATR) and take profit (2.5 x ATR)
- Breakeven: SL moves to entry after price moves 1R in profit
- Rejects: stale data, spread too high, duplicate position

### PC Install
1. Install MT5 from Exness, login DEMO account first
2. File > Open Data Folder > MQL5 > Experts
3. Paste AdverSe_PC.mq5, restart MT5
4. Drag EA onto EURUSD M15 chart, Allow Algo Trading
5. Algo Trading button must be green
6. Experts tab prints SCAN scores every 15 minutes

### Testing rules
- Strategy Tester first: XAUUSD M15, last 3 months, Every tick
- Judge by drawdown and profit factor, not profit alone
- Demo LAB minimum 2 weeks before any LIVE use
- Never increase risk to recover losses

## Stage B: VPS Full Version (next)
Python brain on Windows VPS controlling MT5 Real + MT5 Demo,
phone dashboard for Start / Pause / Kill Switch.
Same scoring, strategies and risk rules as Stage A.

## Warning
No trading system guarantees profit. AdverSe can lose money.
Demo results do not guarantee live results.
