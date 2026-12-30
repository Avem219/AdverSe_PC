# AdverSe MT5 Connector - one class per terminal (Real / Demo)
# Runs only on Windows VPS/PC with MT5 installed.

import MetaTrader5 as mt5

class MT5Account:
    def __init__(self, name, login, password, server, terminal_path):
        self.name = name
        self.login = login
        self.password = password
        self.server = server
        self.terminal_path = terminal_path
        self.connected = False

    def connect(self):
        ok = mt5.initialize(
            path=self.terminal_path,
            login=self.login,
            password=self.password,
            server=self.server,
        )
        if not ok:
            print(f"[{self.name}] MT5 connect FAILED: {mt5.last_error()}")
            self.connected = False
            return False
        info = mt5.account_info()
        if info is not None and info.login != self.login:
            print(f"[{self.name}] LOGIN MISMATCH expected {self.login} got {info.login}")
            mt5.shutdown(); self.connected=False; return False
        if info is not None and ((self.name=="DEMO" and info.trade_mode!=0) or (self.name=="REAL" and info.trade_mode==0)):
            print(f"[{self.name}] ACCOUNT TYPE MISMATCH trade_mode={info.trade_mode}")
            mt5.shutdown(); self.connected=False; return False
        if info is None:
            print(f"[{self.name}] connected but no account info")
            self.connected = False
            return False
        self.connected = True
        print(f"[{self.name}] connected | login={info.login} "
              f"balance={info.balance} equity={info.equity} server={info.server}")
        return True

    def disconnect(self):
        mt5.shutdown()
        self.connected = False

    def account(self):
        info = mt5.account_info()
        if info is not None and info.login != self.login:
            print(f"[{self.name}] LOGIN MISMATCH expected {self.login} got {info.login}")
            mt5.shutdown(); self.connected=False; return False
        if info is not None and ((self.name=="DEMO" and info.trade_mode!=0) or (self.name=="REAL" and info.trade_mode==0)):
            print(f"[{self.name}] ACCOUNT TYPE MISMATCH trade_mode={info.trade_mode}")
            mt5.shutdown(); self.connected=False; return False
        if info is None:
            return None
        return {
            "login": info.login,
            "balance": info.balance,
            "equity": info.equity,
            "margin": info.margin,
            "free_margin": info.margin_free,
            "currency": info.currency,
        }

    def candles(self, symbol, timeframe_minutes=15, count=300):
        timeframe = {
            1: mt5.TIMEFRAME_M1, 5: mt5.TIMEFRAME_M5,
            15: mt5.TIMEFRAME_M15, 30: mt5.TIMEFRAME_M30,
            60: mt5.TIMEFRAME_H1, 240: mt5.TIMEFRAME_H4,
        }.get(timeframe_minutes, mt5.TIMEFRAME_M15)
        if not mt5.symbol_select(symbol, True):
            print(f"[{self.name}] symbol not found: {symbol}")
            return []
        rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, count)
        if rates is None:
            return []
        return [
            {"time": int(r["time"]), "open": float(r["open"]),
             "high": float(r["high"]), "low": float(r["low"]),
             "close": float(r["close"])}
            for r in rates
        ]

    def tick(self, symbol):
        tick = mt5.symbol_info_tick(symbol)
        if tick is None:
            return None
        return {"bid": tick.bid, "ask": tick.ask, "time": tick.time}

    def symbol_specs(self, symbol):
        info = mt5.symbol_info(symbol)
        if info is None:
            return None
        return {
            "point": info.point,
            "spread": info.spread,
            "tick_value": info.trade_tick_value,
            "tick_size": info.trade_tick_size,
            "volume_min": info.volume_min,
            "volume_max": info.volume_max,
            "volume_step": info.volume_step,
            "digits": info.digits,
            "filling_mode": info.filling_mode,
        }

    def open_positions(self, magic):
        positions = mt5.positions_get()
        if not positions:
            return []
        return [
            {"ticket": p.ticket, "symbol": p.symbol, "type": p.type,
             "volume": p.volume, "open_price": p.price_open,
             "sl": p.sl, "tp": p.tp, "profit": p.profit,
             "comment": p.comment}
            for p in positions if p.magic == magic
        ]

    def has_position(self, symbol, direction, magic):
        # direction 1 = buy (type 0), -1 = sell (type 1)
        for position in self.open_positions(magic):
            if position["symbol"] == symbol:
                return True
        return False

    def place_trade(self, signal, lot, magic):
        specs = self.symbol_specs(signal.symbol)
        if specs is None or lot <= 0:
            return False, "bad specs or lot"
        digits = specs["digits"]
        tick = self.tick(signal.symbol)
        if tick is None:
            return False, "no fresh tick"
        fresh = tick["ask"] if signal.direction == 1 else tick["bid"]
        shift = fresh - signal.entry
        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": signal.symbol,
            "volume": lot,
            "type": mt5.ORDER_TYPE_BUY if signal.direction == 1 else mt5.ORDER_TYPE_SELL,
            "price": round(fresh, digits),
            "sl": round(signal.stop_loss + shift, digits),
            "tp": round(signal.take_profit + shift, digits),
            "deviation": 30,
            "magic": magic,
            "comment": f"AdverSe|{signal.strategy}|{signal.score:.0f}",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }
        result = mt5.order_send(request)
        if result is None:
            return False, f"order_send None: {mt5.last_error()}"
        if result.retcode == 10030:
            # IOC rejected by some symbols, retry with FOK then RETURN
            for filling in (mt5.ORDER_FILLING_FOK, mt5.ORDER_FILLING_RETURN):
                request["type_filling"] = filling
                result = mt5.order_send(request)
                if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                    break
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            code = result.retcode if result else "None"
            return False, f"retcode={code} {result.comment if result else ''}"
        return True, f"ticket={result.order}"

    def close_all(self, magic):
        closed = 0
        for position in self.open_positions(magic):
            tick = self.tick(position["symbol"])
            if tick is None:
                continue
            is_buy = position["type"] == 0
            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": position["symbol"],
                "volume": position["volume"],
                "type": mt5.ORDER_TYPE_SELL if is_buy else mt5.ORDER_TYPE_BUY,
                "position": position["ticket"],
                "price": tick["bid"] if is_buy else tick["ask"],
                "deviation": 30,
                "magic": magic,
                "comment": "AdverSe close all",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }
            result = mt5.order_send(request)
            if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                closed += 1
        return closed

    def move_sl_to_breakeven(self, magic):
        moved = 0
        for position in self.open_positions(magic):
            tick = self.tick(position["symbol"])
            if tick is None or position["sl"] == 0:
                continue
            open_price, sl, tp = position["open_price"], position["sl"], position["tp"]
            risk_distance = abs(open_price - sl)
            should_move = False
            if position["type"] == 0 and tick["bid"] - open_price >= risk_distance and sl < open_price:
                should_move = True
            if position["type"] == 1 and open_price - tick["ask"] >= risk_distance and sl > open_price:
                should_move = True
            if should_move:
                result = mt5.order_send({
                    "action": mt5.TRADE_ACTION_SLTP,
                    "symbol": position["symbol"],
                    "position": position["ticket"],
                    "sl": open_price,
                    "tp": tp,
                })
                if result and result.retcode == mt5.TRADE_RETCODE_DONE:
                    moved += 1
        return moved
