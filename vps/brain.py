# AdverSe Brain - market scoring, strategies, risk
# Pure Python, no MT5 dependency. Tested separately, used by engine.py

from dataclasses import dataclass

@dataclass
class Signal:
    symbol: str
    direction: int          # 1 buy, -1 sell, 0 none
    strategy: str
    score: float
    atr: float
    entry: float
    stop_loss: float
    take_profit: float
    reason: str

def ema(values, period):
    if len(values) < period:
        return None
    k = 2 / (period + 1)
    result = sum(values[:period]) / period
    for value in values[period:]:
        result = value * k + result * (1 - k)
    return result

def rsi(closes, period=14):
    if len(closes) < period + 1:
        return None
    gains, losses = [], []
    for i in range(1, len(closes)):
        change = closes[i] - closes[i - 1]
        gains.append(max(change, 0))
        losses.append(max(-change, 0))
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0:
        return 100.0
    return 100 - (100 / (1 + avg_gain / avg_loss))

def atr(highs, lows, closes, period=14):
    if len(closes) < period + 1:
        return None
    ranges = []
    for i in range(1, len(closes)):
        ranges.append(max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        ))
    return sum(ranges[-period:]) / period

def score_market(symbol, candles, spread_price, bid, ask, config):
    """candles: list of dicts with open/high/low/close, oldest first.
    Last candle is current forming candle, we judge on closed candles."""
    closed = candles[:-1]
    if len(closed) < config.EMA_SLOW + 5:
        return Signal(symbol, 0, "None", 0, 0, 0, 0, 0, "not enough candles")

    closes = [c["close"] for c in closed]
    highs = [c["high"] for c in closed]
    lows = [c["low"] for c in closed]

    fast = ema(closes, config.EMA_FAST)
    slow = ema(closes, config.EMA_SLOW)
    rsi_value = rsi(closes, config.RSI_PERIOD)
    atr_value = atr(highs, lows, closes, config.ATR_PERIOD)
    if None in (fast, slow, rsi_value, atr_value) or atr_value == 0:
        return Signal(symbol, 0, "None", 0, 0, 0, 0, 0, "indicator failed")

    if spread_price > atr_value * 0.35:
        return Signal(symbol, 0, "None", 0, atr_value, 0, 0, 0, "spread too high")

    score = 0.0
    direction = 0
    strategy = "None"
    uptrend, downtrend = fast > slow, fast < slow

    if uptrend or downtrend:
        score += 30
    if abs(fast - slow) > atr_value * 0.5:
        score += 20
    if spread_price < atr_value * 0.15:
        score += 15

    if uptrend and 45 < rsi_value < 65:
        score += 25; direction = 1; strategy = "TrendPullback"
    if downtrend and 35 < rsi_value < 55:
        score += 25; direction = -1; strategy = "TrendPullback"

    if uptrend and closes[-1] > highs[-2]:
        score += 10; direction = 1; strategy = "Breakout"
    if downtrend and closes[-1] < lows[-2]:
        score += 10; direction = -1; strategy = "Breakout"

    if direction == 0 and uptrend and rsi_value < 28:
        score += 5; direction = 1; strategy = "RSIReversal"
    if direction == 0 and downtrend and rsi_value > 72:
        score += 5; direction = -1; strategy = "RSIReversal"

    score = min(score, 100.0)
    stop_distance = atr_value * config.ATR_STOP_MULTIPLIER
    take_distance = atr_value * config.ATR_TAKE_MULTIPLIER

    if direction == 1:
        entry, sl, tp = ask, ask - stop_distance, ask + take_distance
    elif direction == -1:
        entry, sl, tp = bid, bid + stop_distance, bid - take_distance
    else:
        entry = sl = tp = 0

    reason = (f"trend={'up' if uptrend else 'down'} rsi={rsi_value:.1f} "
              f"atr={atr_value:.5f} score={score:.0f}")
    return Signal(symbol, direction, strategy, score, atr_value,
                  entry, sl, tp, reason)

def calculate_lot(balance, risk_pct, stop_distance,
                  tick_value, tick_size, volume_min, volume_max, volume_step):
    if balance <= 0 or stop_distance <= 0 or tick_value <= 0 or tick_size <= 0:
        return 0.0
    risk_money = balance * risk_pct / 100.0
    lot = risk_money / ((stop_distance / tick_size) * tick_value)
    if volume_step > 0:
        lot = int(lot / volume_step) * volume_step
    lot = max(volume_min, min(volume_max, lot))
    return round(lot, 2)

class RiskEngine:
    """Tracks daily/weekly loss and drawdown for LIVE account."""

    def __init__(self, config, starting_balance):
        self.config = config
        self.day_balance = starting_balance
        self.week_balance = starting_balance
        self.peak_equity = starting_balance
        self.emergency_stop = False

    def new_day(self, balance):
        self.day_balance = balance

    def new_week(self, balance):
        self.week_balance = balance

    def check(self, equity, margin, open_trades):
        """Returns (allowed, reason)."""
        if self.emergency_stop:
            return False, "emergency stop active"
        self.peak_equity = max(self.peak_equity, equity)
        if self.day_balance > 0:
            daily_loss = (self.day_balance - equity) / self.day_balance * 100
            if daily_loss >= self.config.DAILY_LOSS_LIMIT_PCT:
                return False, f"daily loss limit {daily_loss:.2f}%"
        if self.week_balance > 0:
            weekly_loss = (self.week_balance - equity) / self.week_balance * 100
            if weekly_loss >= self.config.WEEKLY_LOSS_LIMIT_PCT:
                return False, f"weekly loss limit {weekly_loss:.2f}%"
        if self.peak_equity > 0:
            drawdown = (self.peak_equity - equity) / self.peak_equity * 100
            if drawdown >= self.config.MAX_DRAWDOWN_PCT:
                self.emergency_stop = True
                return False, f"max drawdown {drawdown:.2f}%, emergency stop"
        if equity > 0 and margin / equity * 100 >= self.config.MAX_MARGIN_PCT:
            return False, "margin limit"
        if open_trades >= self.config.MAX_LIVE_TRADES:
            return False, "max live trades open"
        return True, "ok"
