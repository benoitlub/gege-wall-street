"""Fixed hypothesis, historical research only; no orders."""
import json, math
from pathlib import Path
from quantum_gauss import collect

def evaluate(rows,cost=.003):
    if len(rows)<300 or not 0<=cost<.1: raise ValueError("Invalid sample or cost")
    data=[(int(r[0]),*[float(r[i]) for i in (1,2,3,4)]) for r in rows]
    if any(not all(math.isfinite(x) and x>0 for x in r[1:]) or r[2]<max(r[1],r[4]) or r[3]>min(r[1],r[4]) for r in data): raise ValueError("Invalid OHLC")
    if any(b[0]-a[0]!=60 for a,b in zip(data,data[1:])): raise ValueError("Missing candles")
    fast=slow=data[0][4]; atr=data[0][2]-data[0][3]
    cash=1.; units=0.; trades=0; pending=None; entry=0.; peak=1.; dd=0.
    start=data[240][1]
    for i,(t,o,h,l,c) in enumerate(data):
        if pending=="buy" and not units:
            units=cash*(1-cost)/o; cash=0.; entry=o; trades+=1
        elif pending=="sell" and units:
            cash=units*o*(1-cost); units=0.; trades+=1
        pending=None
        prev=data[max(0,i-1)][4]
        fast+=(c-fast)*2/51; slow+=(c-slow)*2/201
        atr+=(max(h-l,abs(h-prev),abs(l-prev))-atr)/14
        if i>=240:
            if units and (fast<=slow or c<entry-2*atr or c>entry+3*atr): pending="sell"
            elif not units and fast>slow and l<=fast<=c and atr/c>2*cost: pending="buy"
            equity=cash+units*c*(1-cost)
            peak=max(peak,equity); dd=max(dd,1-equity/peak)
    final=cash+units*data[-1][4]*(1-cost)
    return {"net_return":final-1,"cash_return":0,"buy_hold_return":data[-1][4]/start*(1-cost)**2-1,"executions":trades,"drawdown":dd,"open_position_marked_net":bool(units),"cost_per_side":cost,"candles":len(data),"first":data[240][0],"last":data[-1][0]}

if __name__=="__main__":
    rows=collect()
    report={"mode":"historical_research_only","market":"Kraken BTC/USD","interval_seconds":60,"promotion":False,"limitations":["Fixed hypothesis, not prospective proof","Assumed aggregate costs, not observed spread or slippage","Next candle open execution proxy"],"results":[evaluate(rows,c) for c in (.001,.003,.006)]}
    Path("docs/ema_atr_exam.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
