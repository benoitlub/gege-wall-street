"""Independent paper experiments, not orders or deployable short strategies."""
import json, math, os, time
from pathlib import Path
from historical_lab import candles

PAIRS=("XBTEUR","ETHEUR","SOLEUR")
RULES=[(family,n,k) for family in ("trend","reversal","breakout") for n in (10,20,40) for k in (.005,.01)]
COST=.003
def signal(h,rule):
    family,n,k=rule
    p=h[-1]; avg=sum(h[-n:])/n
    if family=="breakout":
        return 1 if p>max(h[-n-1:-1])*(1+k) else -1 if p<min(h[-n-1:-1])*(1-k) else 0
    v=p/avg-1
    s=1 if v>k else -1 if v<-k else 0
    return -s if family=="reversal" else s

def advance(s,stamp,price,target):
    if not math.isfinite(price) or price<=0 or target not in (-1,0,1): raise ValueError("Invalid input")
    if stamp<=s.get("last",0): return s
    equity=s.get("equity",20.)
    pos=s.get("position",0)
    if pos:
        pnl=max(-s["budget"],s["budget"]*(pos*(price/s["entry"]-1)-2*COST-(.0001*max(1,(stamp-s["last"])/3600) if pos<0 else 0)))
        equity+=pnl
        s["closed"]=s.get("closed",0)+1
        s["wins"]=s.get("wins",0)+int(pnl>0)
        s["losses"]=s.get("losses",0)+int(pnl<0)
        s["last_net"]=pnl
        s["daily_loss"]=(s.get("daily_loss",0) if s["last"]//86400==stamp//86400 else 0)+max(0,-pnl)
    elif s.get("last",0)//86400!=stamp//86400: s["daily_loss"]=0
    peak=max(s.get("peak",20.),equity)
    dd=max(s.get("drawdown",0),1-equity/peak)
    target=target if equity>=10 and s.get("daily_loss",0)<1 and dd<.10 else 0
    s.update(equity=equity,peak=peak,drawdown=dd,last=stamp,position=target,entry=price,budget=equity*.02 if target else 0)
    return s

def main():
    path=Path("docs/swarm.json")
    d=json.loads(path.read_text()) if path.exists() else {"mode":"independent_paper_only","strategies":{}}
    if d["mode"]!="independent_paper_only": raise ValueError("Invalid mode")
    errors={}
    for pair in PAIRS:
        try:
            rows=candles(pair)
            stamp=int(rows[-1][0])+3600
            h=[float(r[4]) for r in rows]
            if time.time()-stamp>10800 or any(not math.isfinite(p) or p<=0 for p in h): raise ValueError("Stale or invalid candles")
            for rule in RULES:
                key=pair+":"+":".join(map(str,rule))
                advance(d["strategies"].setdefault(key,{}),stamp,h[-1],signal(h,rule))
        except Exception as e: errors[pair]=type(e).__name__
    d.update(updated=int(time.time()),errors=errors,initial_per_strategy=20,planned_strategies=len(PAIRS)*len(RULES),limitations=["Independent capital; never sum as portfolio","Closed hourly candle proxy, not executable bid/ask","Hypothetical shorts with assumed costs and bounded loss, no verified borrow","No replay of missed cycles; no live orders","Ranking exploratory; no automatic promotion"])
    d["ranking"]=sorted(d["strategies"],key=lambda k:d["strategies"][k].get("equity",20)-20-40*d["strategies"][k].get("drawdown",0),reverse=True)
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(d,indent=2));os.replace(tmp,path)
if __name__=="__main__":main()
