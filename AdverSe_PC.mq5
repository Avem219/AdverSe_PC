#property strict
#property version "1.00"
#include <Trade/Trade.mqh>
CTrade trade;

enum AdverSeMode { LAB_DEMO, LIVE_REAL };
input AdverSeMode RunMode = LAB_DEMO;
input string SymbolsList = "XAUUSD,GBPUSD,EURUSD,USDJPY,GBPJPY";
input ENUM_TIMEFRAMES Timeframe = PERIOD_M15;
input double RiskPerTradePct = 0.25;
input double DailyLossLimitPct = 1.0;
input double WeeklyLossLimitPct = 3.0;
input double MaxDrawdownPct = 8.0;
input int MaxLiveTrades = 3;
input int MaxLabTrades = 100;
input double MinimumScore = 65.0;
input long MagicNumber = 20261230;

string symbols[];
double dayStartBalance = 0, weekStartBalance = 0, peakEquity = 0;
datetime currentDay = 0, currentWeek = 0, lastBarTime = 0;
bool emergencyStop = false;

int OnInit()
{
   trade.SetExpertMagicNumber(MagicNumber);
   trade.SetDeviationInPoints(30);
   int count = StringSplit(SymbolsList, ',', symbols);
   if(count <= 0) return INIT_FAILED;
   for(int i = 0; i < count; i++)
   {
      StringTrimLeft(symbols[i]); StringTrimRight(symbols[i]);
      if(!SymbolSelect(symbols[i], true))
         Print("AdverSe WARNING symbol not found: ", symbols[i], " check Exness suffix");
   }
   dayStartBalance = weekStartBalance = peakEquity = AccountInfoDouble(ACCOUNT_BALANCE);
   currentDay = iTime(_Symbol, PERIOD_D1, 0);
   currentWeek = iTime(_Symbol, PERIOD_W1, 0);
   Print("AdverSe PC started | Mode=", EnumToString(RunMode),
         " | Account=", AccountInfoInteger(ACCOUNT_LOGIN),
         " | Balance=", DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE),2));
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { Comment(""); }

double BufferValue(int handle, int shift = 1)
{
   double values[];
   if(handle == INVALID_HANDLE || CopyBuffer(handle, 0, shift, 1, values) < 1) return 0;
   return values[0];
}

int CountMyTrades()
{
   int total = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(PositionSelectByTicket(ticket) && PositionGetInteger(POSITION_MAGIC) == MagicNumber) total++;
   }
   return total;
}

bool HasPosition(string symbol, ENUM_POSITION_TYPE type)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(PositionSelectByTicket(ticket) &&
         PositionGetInteger(POSITION_MAGIC) == MagicNumber &&
         PositionGetString(POSITION_SYMBOL) == symbol &&
         (ENUM_POSITION_TYPE)PositionGetInteger(POSITION_TYPE) == type) return true;
   }
   return false;
}

void CloseAllMyTrades(string reason)
{
   Print("AdverSe closing all: ", reason);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(PositionSelectByTicket(ticket) && PositionGetInteger(POSITION_MAGIC) == MagicNumber)
         trade.PositionClose(ticket);
   }
}

bool RiskAllowed()
{
   if(emergencyStop) return false;
   if(RunMode == LAB_DEMO) return CountMyTrades() < MaxLabTrades;
   double equity = AccountInfoDouble(ACCOUNT_EQUITY);
   peakEquity = MathMax(peakEquity, equity);
   if(dayStartBalance > 0 && (dayStartBalance - equity) / dayStartBalance * 100.0 >= DailyLossLimitPct)
   { Print("AdverSe daily loss limit hit"); return false; }
   if(weekStartBalance > 0 && (weekStartBalance - equity) / weekStartBalance * 100.0 >= WeeklyLossLimitPct)
   { Print("AdverSe weekly loss limit hit"); return false; }
   if(peakEquity > 0 && (peakEquity - equity) / peakEquity * 100.0 >= MaxDrawdownPct)
   { emergencyStop = true; CloseAllMyTrades("max drawdown"); return false; }
   if(equity > 0 && AccountInfoDouble(ACCOUNT_MARGIN) / equity * 100.0 >= 20.0) return false;
   return CountMyTrades() < MaxLiveTrades;
}

double CalculateLot(string symbol, double stopDistance)
{
   double riskPct = (RunMode == LAB_DEMO ? 1.0 : RiskPerTradePct);
   double riskMoney = AccountInfoDouble(ACCOUNT_BALANCE) * riskPct / 100.0;
   double tickValue = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickSize = SymbolInfoDouble(symbol, SYMBOL_TRADE_TICK_SIZE);
   if(riskMoney <= 0 || tickValue <= 0 || tickSize <= 0 || stopDistance <= 0) return 0;
   double lot = riskMoney / ((stopDistance / tickSize) * tickValue);
   double step = SymbolInfoDouble(symbol, SYMBOL_VOLUME_STEP);
   if(step > 0) lot = MathFloor(lot / step) * step;
   lot = MathMax(SymbolInfoDouble(symbol, SYMBOL_VOLUME_MIN),
         MathMin(SymbolInfoDouble(symbol, SYMBOL_VOLUME_MAX), lot));
   return NormalizeDouble(lot, 2);
}

double ScoreMarket(string symbol, int &direction, string &strategy, double &atr)
{
   direction = 0; strategy = "None"; atr = 0;
   if(!SymbolInfoInteger(symbol, SYMBOL_SELECT)) return 0;
   if(SymbolInfoInteger(symbol, SYMBOL_TRADE_MODE) != SYMBOL_TRADE_MODE_FULL) return 0;
   datetime lastTick = (datetime)SymbolInfoInteger(symbol, SYMBOL_TIME);
   if(TimeCurrent() - lastTick > 300) return 0; // stale data, reject

   int fastHandle = iMA(symbol, Timeframe, 50, 0, MODE_EMA, PRICE_CLOSE);
   int slowHandle = iMA(symbol, Timeframe, 200, 0, MODE_EMA, PRICE_CLOSE);
   int rsiHandle = iRSI(symbol, Timeframe, 14, PRICE_CLOSE);
   int atrHandle = iATR(symbol, Timeframe, 14);
   if(fastHandle == INVALID_HANDLE || slowHandle == INVALID_HANDLE ||
      rsiHandle == INVALID_HANDLE || atrHandle == INVALID_HANDLE) return 0;

   double fast = BufferValue(fastHandle), slow = BufferValue(slowHandle);
   double rsi = BufferValue(rsiHandle); atr = BufferValue(atrHandle);
   double close1 = iClose(symbol, Timeframe, 1);
   double high2 = iHigh(symbol, Timeframe, 2), low2 = iLow(symbol, Timeframe, 2);
   IndicatorRelease(fastHandle); IndicatorRelease(slowHandle);
   IndicatorRelease(rsiHandle); IndicatorRelease(atrHandle);
   if(fast == 0 || slow == 0 || atr == 0) return 0;

   double score = 0;
   bool uptrend = fast > slow, downtrend = fast < slow;
   if(uptrend || downtrend) score += 30;
   if(MathAbs(fast - slow) > atr * 0.5) score += 20;
   double spreadPrice = SymbolInfoInteger(symbol, SYMBOL_SPREAD) * SymbolInfoDouble(symbol, SYMBOL_POINT);
   if(spreadPrice < atr * 0.15) score += 15;
   else if(spreadPrice > atr * 0.35) return 0; // spread too expensive

   if(uptrend && rsi > 45 && rsi < 65) { score += 25; direction = 1; strategy = "TrendPullback"; }
   if(downtrend && rsi < 55 && rsi > 35) { score += 25; direction = -1; strategy = "TrendPullback"; }
   if(uptrend && close1 > high2) { score += 10; direction = 1; strategy = "Breakout"; }
   if(downtrend && close1 < low2) { score += 10; direction = -1; strategy = "Breakout"; }
   if(direction == 0 && rsi < 28) { score += 5; direction = 1; strategy = "RSIReversal"; }
   if(direction == 0 && rsi > 72) { score += 5; direction = -1; strategy = "RSIReversal"; }
   return MathMin(score, 100.0);
}

void ExecuteTrade(string symbol, int direction, string strategy, double atr, double score)
{
   ENUM_POSITION_TYPE type = direction == 1 ? POSITION_TYPE_BUY : POSITION_TYPE_SELL;
   if(HasPosition(symbol, type)) return;
   double stopDistance = atr * 1.5, takeDistance = atr * 2.5;
   double lot = CalculateLot(symbol, stopDistance);
   if(lot <= 0 || stopDistance <= 0) return;
   string comment = "AdverSe|" + strategy + "|" + DoubleToString(score, 0);
   bool ok = false;
   if(direction == 1)
   {
      double ask = SymbolInfoDouble(symbol, SYMBOL_ASK);
      ok = trade.Buy(lot, symbol, ask, ask - stopDistance, ask + takeDistance, comment);
   }
   else
   {
      double bid = SymbolInfoDouble(symbol, SYMBOL_BID);
      ok = trade.Sell(lot, symbol, bid, bid + stopDistance, bid - takeDistance, comment);
   }
   Print("AdverSe ", ok ? "OPENED " : "FAILED ", symbol, " ", strategy,
         " score=", DoubleToString(score,0), " lot=", DoubleToString(lot,2),
         " retcode=", trade.ResultRetcode());
}

void ScanMarkets()
{
   if(!RiskAllowed()) return;
   string bestSymbol = "", bestStrategy = "";
   double bestScore = 0, bestAtr = 0; int bestDirection = 0;
   for(int i = 0; i < ArraySize(symbols); i++)
   {
      int direction; string strategy; double atr;
      double score = ScoreMarket(symbols[i], direction, strategy, atr);
      Print("SCAN ", symbols[i], " score=", DoubleToString(score,0),
            " dir=", direction, " strategy=", strategy);
      if(direction == 0 || score < MinimumScore) continue;
      if(RunMode == LAB_DEMO) ExecuteTrade(symbols[i], direction, strategy, atr, score);
      else if(score > bestScore)
      { bestScore = score; bestSymbol = symbols[i]; bestDirection = direction; bestStrategy = strategy; bestAtr = atr; }
   }
   if(RunMode == LIVE_REAL && bestSymbol != "")
      ExecuteTrade(bestSymbol, bestDirection, bestStrategy, bestAtr, bestScore);
   Comment("AdverSe PC | ", EnumToString(RunMode),
           "\nBalance: ", DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE),2),
           " Equity: ", DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY),2),
           "\nOpen trades: ", CountMyTrades(),
           "\nBest market: ", bestSymbol == "" ? "scanning" : bestSymbol);
}

void ManagePositions()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(!PositionSelectByTicket(ticket) || PositionGetInteger(POSITION_MAGIC) != MagicNumber) continue;
      string symbol = PositionGetString(POSITION_SYMBOL);
      double open = PositionGetDouble(POSITION_PRICE_OPEN);
      double sl = PositionGetDouble(POSITION_SL), tp = PositionGetDouble(POSITION_TP);
      double riskDistance = MathAbs(open - sl);
      if(riskDistance <= 0) continue;
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY &&
         SymbolInfoDouble(symbol, SYMBOL_BID) - open >= riskDistance && sl < open)
         trade.PositionModify(ticket, open, tp);
      if(PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_SELL &&
         open - SymbolInfoDouble(symbol, SYMBOL_ASK) >= riskDistance && sl > open)
         trade.PositionModify(ticket, open, tp);
   }
}

void OnTick()
{
   datetime day = iTime(_Symbol, PERIOD_D1, 0), week = iTime(_Symbol, PERIOD_W1, 0);
   if(day != currentDay) { currentDay = day; dayStartBalance = AccountInfoDouble(ACCOUNT_BALANCE); }
   if(week != currentWeek) { currentWeek = week; weekStartBalance = AccountInfoDouble(ACCOUNT_BALANCE); }
   ManagePositions();
   datetime bar = iTime(_Symbol, Timeframe, 0);
   if(bar == lastBarTime) return;
   lastBarTime = bar;
   ScanMarkets();
}
