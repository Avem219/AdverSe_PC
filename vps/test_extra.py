import config
from brain import score_market, calculate_lot, RiskEngine

def candles(step_up, step_down, count=260):
    price=100.0; out=[]
    for i in range(count):
        price += step_up if i%2==0 else step_down
        out.append({"open":price,"high":price+0.2,"low":price-0.2,"close":price})
    return out, price

# Healthy uptrend pullback rhythm should BUY
c,p=candles(0.10,-0.06)
s=score_market("XAUUSD",c,0.01,p,p+0.01,config)
print("BUY TEST:",s)
assert s.direction==1 and s.stop_loss<s.entry<s.take_profit

# Healthy downtrend rhythm should SELL
c,p=candles(-0.10,0.06)
s=score_market("EURUSD",c,0.0001,p-0.0001,p,config)
print("SELL TEST:",s)
assert s.direction==-1 and s.take_profit<s.entry<s.stop_loss

# Lot scales with balance, never negative
assert calculate_lot(10000,0.25,5.0,1.0,0.01,0.01,50,0.01)==0.05
assert calculate_lot(0,0.25,5.0,1.0,0.01,0.01,50,0.01)==0.0
print("LOT TESTS OK")

# Risk blocks: margin, max trades, drawdown emergency
r=RiskEngine(config,1000); assert not r.check(1000,900,0)[0]
r=RiskEngine(config,1000); assert not r.check(1000,0,99)[0]
r=RiskEngine(config,1000); r.check(1200,0,0)
allowed,reason=r.check(1000,0,0)
print("DRAWDOWN:",allowed,reason)
assert not allowed and r.emergency_stop
print("\nEXTRA TESTS PASSED")
