# Run: python test_brain.py
# No MT5 needed. Tests scoring, lot size, risk engine with fake data.

import math
import config
from brain import score_market, calculate_lot, RiskEngine

def make_candles(trend=0.05, count=260):
    candles = []
    for i in range(count):
        close = 100 + i * trend + math.sin(i / 5) * 0.3
        candles.append({
            "open": close - 0.05, "high": close + 0.2,
            "low": close - 0.2, "close": close,
        })
    return candles

# 1. Uptrend should score high and lean buy
signal = score_market("XAUUSD", make_candles(0.05), 0.01, 112.9, 113.0, config)
print("UPTREND:", signal)
assert signal.score >= 50, "uptrend score too low"

# 2. Downtrend should lean sell
signal = score_market("EURUSD", make_candles(-0.05), 0.0001, 87.0, 87.01, config)
print("DOWNTREND:", signal)
assert signal.direction in (-1, 0)

# 3. Huge spread must reject
signal = score_market("XAUUSD", make_candles(), 999, 113, 113.1, config)
print("SPREAD REJECT:", signal.reason)
assert signal.direction == 0 and signal.score == 0

# 4. Lot calculation: $1000 balance, 0.25% risk = $2.50 risk
lot = calculate_lot(1000, 0.25, 5.0, 1.0, 0.01, 0.01, 50, 0.01)
print("LOT:", lot)
assert lot == 0.01  # minimum lot, risk money too small for bigger

# 5. Risk engine: daily loss limit blocks
risk = RiskEngine(config, 1000)
allowed, reason = risk.check(equity=985, margin=0, open_trades=0)
print("RISK DAILY:", allowed, reason)
assert not allowed  # 1.5% loss exceeds 1% daily limit

# 6. Risk engine: healthy account allowed
risk = RiskEngine(config, 1000)
allowed, reason = risk.check(equity=1005, margin=10, open_trades=1)
print("RISK OK:", allowed, reason)
assert allowed

print("\nALL TESTS PASSED")
