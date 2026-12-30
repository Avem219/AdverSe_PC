# Phone scanner: Yahoo live data + AdverSe brain. Manual demo trading only.
import json, urllib.request, urllib.parse
import config
from brain import score_market

MAP={"XAUUSD":("GC=F",0.30),"GBPUSD":("GBPUSD=X",0.00015),
"EURUSD":("EURUSD=X",0.00010),"USDJPY":("USDJPY=X",0.015),
"GBPJPY":("GBPJPY=X",0.025)}

def candles(ticker):
    q=urllib.parse.quote(ticker)
    url=f"https://query1.finance.yahoo.com/v8/finance/chart/{q}?interval=15m&range=1mo"
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
    data=json.load(urllib.request.urlopen(req,timeout=20))
    r=data["chart"]["result"][0]["indicators"]["quote"][0]
    out=[]
    for o,h,l,c in zip(r["open"],r["high"],r["low"],r["close"]):
        if None not in (o,h,l,c):
            out.append({"open":o,"high":h,"low":l,"close":c})
    return out[-300:]

for symbol,(ticker,spread) in MAP.items():
    try:
        c=candles(ticker); price=c[-1]["close"]
        s=score_market(symbol,c,spread,price-spread/2,price+spread/2,config)
        action={1:"BUY",-1:"SELL",0:"WAIT"}[s.direction]
        if s.direction==0 or s.score<config.MINIMUM_SCORE: action="WAIT"
        print(f"{symbol} price={price:.5f} score={s.score:.0f} {action} {s.strategy} | {s.reason}")
        if action!="WAIT":
            print(f"  DEMO ONLY entry~{s.entry:.5f} SL={s.stop_loss:.5f} TP={s.take_profit:.5f} lot=0.01")
    except Exception as e:
        print(symbol,"ERROR",e)
print("Check Exness MT5 price before any manual demo trade. Gold Yahoo is futures, small offset from spot.")
