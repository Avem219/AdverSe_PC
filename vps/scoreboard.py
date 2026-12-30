# AdverSe Scoreboard - which lab strategy deserves LIVE?
# Reads closed demo trades from MT5 history, groups by strategy in comment.
# Run on VPS: python scoreboard.py

from collections import defaultdict

import MetaTrader5 as mt5
import config

def strategy_stats():
    if not mt5.initialize(path=config.DEMO_TERMINAL_PATH,
                          login=config.DEMO_LOGIN,
                          password=config.DEMO_PASSWORD,
                          server=config.DEMO_SERVER):
        print("Demo MT5 connect failed:", mt5.last_error())
        return {}

    deals = mt5.history_deals_get(0, 9999999999)
    mt5.shutdown()
    if not deals:
        print("No closed deals yet. Lab needs to trade first.")
        return {}

    stats = defaultdict(lambda: {"trades": 0, "wins": 0, "gross_profit": 0.0,
                                 "gross_loss": 0.0, "net": 0.0, "symbols": set()})
    for deal in deals:
        if deal.magic != config.MAGIC_NUMBER or deal.entry != mt5.DEAL_ENTRY_OUT:
            continue
        # comment format: AdverSe|TrendPullback|80
        parts = deal.comment.split("|")
        strategy = parts[1] if len(parts) > 1 else "Unknown"
        profit = deal.profit + deal.swap + deal.commission
        row = stats[strategy]
        row["trades"] += 1
        row["net"] += profit
        row["symbols"].add(deal.symbol)
        if profit > 0:
            row["wins"] += 1
            row["gross_profit"] += profit
        else:
            row["gross_loss"] += abs(profit)
    return stats

def report():
    stats = strategy_stats()
    if not stats:
        return
    print(f"{'Strategy':<16} {'Trades':>6} {'Win%':>6} {'PF':>6} {'Net':>10}  Verdict")
    print("-" * 70)
    for strategy, row in sorted(stats.items(), key=lambda x: x[1]["net"], reverse=True):
        win_rate = row["wins"] / row["trades"] * 100 if row["trades"] else 0
        profit_factor = (row["gross_profit"] / row["gross_loss"]
                         if row["gross_loss"] > 0 else float("inf"))
        if row["trades"] < config.PROMOTION_MIN_TRADES:
            verdict = f"TESTING ({row['trades']}/{config.PROMOTION_MIN_TRADES} trades)"
        elif profit_factor >= config.PROMOTION_MIN_PROFIT_FACTOR and row["net"] > 0:
            verdict = "PROMOTE TO LIVE"
        else:
            verdict = "KILL, do not trade live"
        print(f"{strategy:<16} {row['trades']:>6} {win_rate:>5.1f}% "
              f"{profit_factor:>6.2f} {row['net']:>10.2f}  {verdict}")
        print(f"{'':<16} symbols: {', '.join(sorted(row['symbols']))}")

if __name__ == "__main__":
    report()
