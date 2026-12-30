# AdverSe VPS Full Version - Configuration
# NEVER commit real passwords. Fill them only on the VPS.

# --- Mode ---
# "LAB"  = demo only, unlimited testing
# "LIVE" = real trades + demo lab together
MODE = "LAB"

# --- Accounts (fill on VPS only, leave blank in GitHub) ---
REAL_LOGIN = 0
REAL_PASSWORD = ""
REAL_SERVER = ""          # e.g. Exness-MT5Real8, copy from MT5 login screen
REAL_TERMINAL_PATH = r"C:\AdverSe\MT5-Real\terminal64.exe"

DEMO_LOGIN = 0
DEMO_PASSWORD = ""
DEMO_SERVER = ""          # e.g. Exness-MT5Trial
DEMO_TERMINAL_PATH = r"C:\AdverSe\MT5-Demo\terminal64.exe"

# --- Markets ---
# Must match Exness Market Watch exactly, including any suffix
SYMBOLS = ["XAUUSD", "GBPUSD", "EURUSD", "USDJPY", "GBPJPY"]
TIMEFRAME_MINUTES = 15
SCAN_EVERY_SECONDS = 60

# --- Scoring ---
MINIMUM_SCORE = 65        # below this, no trade
EMA_FAST = 50
EMA_SLOW = 200
RSI_PERIOD = 14
ATR_PERIOD = 14
ATR_STOP_MULTIPLIER = 1.5
ATR_TAKE_MULTIPLIER = 2.5

# --- Risk rules, LIVE ---
RISK_PER_TRADE_PCT = 0.25
DAILY_LOSS_LIMIT_PCT = 1.0
WEEKLY_LOSS_LIMIT_PCT = 3.0
MAX_DRAWDOWN_PCT = 8.0
MAX_LIVE_TRADES = 3
MAX_MARGIN_PCT = 20.0
MAX_COMBINED_EXPOSURE_PCT = 0.75

# --- Lab rules, DEMO ---
LAB_RISK_PER_TRADE_PCT = 1.0
MAX_LAB_TRADES = 100
# Strategy promotion to LIVE requires all of these in lab:
PROMOTION_MIN_TRADES = 100
PROMOTION_MIN_PROFIT_FACTOR = 1.3
PROMOTION_MAX_DRAWDOWN_PCT = 8.0

# --- Dashboard, phone control ---
DASHBOARD_HOST = "0.0.0.0"
DASHBOARD_PORT = 8000
DASHBOARD_PASSWORD = ""   # set on VPS only, protects Start/Kill buttons

MAGIC_NUMBER = 20261230
DATABASE_PATH = "adverse.db"
LOG_PATH = "adverse.log"
