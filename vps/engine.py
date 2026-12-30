# AdverSe Engine - main loop
# LAB mode: demo trades all qualifying signals
# LIVE mode: demo lab continues + real trades best signal only

import time
import logging
from datetime import datetime, timezone

import config
from brain import score_market, calculate_lot, RiskEngine
from mt5_connector import MT5Account

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(config.LOG_PATH), logging.StreamHandler()],
)
log = logging.getLogger("AdverSe")

class AdverSeEngine:
    def __init__(self):
        self.running = False
        self.paused = False
        self.last_scan = None
        self.last_signals = []
        self.demo = MT5Account("DEMO", config.DEMO_LOGIN, config.DEMO_PASSWORD,
                               config.DEMO_SERVER, config.DEMO_TERMINAL_PATH)
        self.real = MT5Account("REAL", config.REAL_LOGIN, config.REAL_PASSWORD,
                               config.REAL_SERVER, config.REAL_TERMINAL_PATH)
        self.risk = None
        self.current_day = None
        self.current_week = None

    def scan_account(self, account):
        """Connect, scan all symbols, return signals. Caller trades then disconnects."""
        if not account.connect():
            return []
        signals = []
        for symbol in config.SYMBOLS:
            candles = account.candles(symbol, config.TIMEFRAME_MINUTES, 300)
            tick = account.tick(symbol)
            specs = account.symbol_specs(symbol)
            if not candles or tick is None or specs is None:
                log.warning("%s %s no data", account.name, symbol)
                continue
            spread_price = specs["spread"] * specs["point"]
            signal = score_market(symbol, candles, spread_price,
                                  tick["bid"], tick["ask"], config)
            signals.append(signal)
            log.info("%s SCAN %s score=%.0f dir=%s %s | %s",
                     account.name, symbol, signal.score, signal.direction,
                     signal.strategy, signal.reason)
        return signals

    def trade_lab(self):
        signals = self.scan_account(self.demo)
        if not self.demo.connected:
            return
        try:
            account_info = self.demo.account()
            if account_info is None:
                return
            open_trades = self.demo.open_positions(config.MAGIC_NUMBER)
            self.demo.move_sl_to_breakeven(config.MAGIC_NUMBER)
            for signal in signals:
                if signal.direction == 0 or signal.score < config.MINIMUM_SCORE:
                    continue
                if len(open_trades) >= config.MAX_LAB_TRADES:
                    break
                if self.demo.has_position(signal.symbol, signal.direction, config.MAGIC_NUMBER):
                    continue
                specs = self.demo.symbol_specs(signal.symbol)
                if specs is None:
                    continue
                stop_distance = abs(signal.entry - signal.stop_loss)
                lot = calculate_lot(account_info["balance"], config.LAB_RISK_PER_TRADE_PCT,
                                    stop_distance, specs["tick_value"], specs["tick_size"],
                                    specs["volume_min"], specs["volume_max"], specs["volume_step"])
                ok, message = self.demo.place_trade(signal, lot, config.MAGIC_NUMBER)
                log.info("LAB %s %s lot=%s -> %s %s", signal.symbol,
                         signal.strategy, lot, ok, message)
        finally:
            self.demo.disconnect()
        self.last_signals = signals

    def trade_live(self):
        signals = self.scan_account(self.real)
        if not self.real.connected:
            return
        try:
            account_info = self.real.account()
            if account_info is None:
                return
            if self.risk is None:
                self.risk = RiskEngine(config, account_info["balance"])
            self.roll_day_week(account_info["balance"])
            open_trades = self.real.open_positions(config.MAGIC_NUMBER)
            self.real.move_sl_to_breakeven(config.MAGIC_NUMBER)

            allowed, reason = self.risk.check(
                account_info["equity"], account_info["margin"], len(open_trades))
            if not allowed:
                log.warning("LIVE blocked: %s", reason)
                if self.risk.emergency_stop:
                    closed = self.real.close_all(config.MAGIC_NUMBER)
                    log.warning("EMERGENCY STOP closed %s trades", closed)
                return

            qualifying = [s for s in signals
                          if s.direction != 0 and s.score >= config.MINIMUM_SCORE]
            if not qualifying:
                log.info("LIVE no qualifying market, waiting")
                return
            best = max(qualifying, key=lambda s: s.score)
            if self.real.has_position(best.symbol, best.direction, config.MAGIC_NUMBER):
                log.info("LIVE already in %s, skipping", best.symbol)
                return
            specs = self.real.symbol_specs(best.symbol)
            if specs is None:
                return
            stop_distance = abs(best.entry - best.stop_loss)
            lot = calculate_lot(account_info["balance"], config.RISK_PER_TRADE_PCT,
                                stop_distance, specs["tick_value"], specs["tick_size"],
                                specs["volume_min"], specs["volume_max"], specs["volume_step"])
            ok, message = self.real.place_trade(best, lot, config.MAGIC_NUMBER)
            log.info("LIVE BEST %s %s score=%.0f lot=%s -> %s %s",
                     best.symbol, best.strategy, best.score, lot, ok, message)
        finally:
            self.real.disconnect()

    def roll_day_week(self, balance):
        now = datetime.now(timezone.utc)
        day, week = now.date(), now.isocalendar()[1]
        if self.current_day is None:
            self.current_day, self.current_week = day, week
            return
        if day != self.current_day:
            self.current_day = day
            self.risk.new_day(balance)
            log.info("New trading day, balance=%s", balance)
        if week != self.current_week:
            self.current_week = week
            self.risk.new_week(balance)
            log.info("New trading week, balance=%s", balance)

    def kill_switch(self):
        """Close all real trades and stop. Called from dashboard."""
        self.paused = True
        if self.real.connect():
            try:
                closed = self.real.close_all(config.MAGIC_NUMBER)
                log.warning("KILL SWITCH closed %s real trades", closed)
                return closed
            finally:
                self.real.disconnect()
        return 0

    def status(self):
        return {
            "mode": config.MODE,
            "running": self.running,
            "paused": self.paused,
            "last_scan": str(self.last_scan),
            "signals": [
                {"symbol": s.symbol, "score": s.score, "direction": s.direction,
                 "strategy": s.strategy, "reason": s.reason}
                for s in self.last_signals
            ],
        }

    def run(self):
        self.running = True
        log.info("AdverSe engine started, MODE=%s", config.MODE)
        while self.running:
            if self.paused:
                time.sleep(5)
                continue
            try:
                self.trade_lab()
                if config.MODE == "LIVE":
                    self.trade_live()
                self.last_scan = datetime.now(timezone.utc)
            except Exception:
                log.exception("Engine scan crashed, continuing")
            time.sleep(config.SCAN_EVERY_SECONDS)

if __name__ == "__main__":
    AdverSeEngine().run()
