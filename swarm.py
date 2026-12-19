"""Independent paper experiments, not orders or deployable short strategies."""
import json, math, time
from pathlib import Path
from historical_lab import candles
from feuchroll import observe as observe_feuchroll

from collection import PAIRS, closed_candles, record, save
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

def advance(s,stamp,price,target,allocation=.02):
    if not math.isfinite(allocation) or not 0 < allocation <= 1: raise ValueError("Invalid paper allocation")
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
        s["last_held_seconds"] = stamp - s["last"]
        s["daily_loss"]=(s.get("daily_loss",0) if s["last"]//86400==stamp//86400 else 0)+max(0,-pnl)
    elif s.get("last",0)//86400!=stamp//86400: s["daily_loss"]=0
    peak=max(s.get("peak",20.),equity)
    dd=max(s.get("drawdown",0),1-equity/peak)
    target=target if equity>=10 and s.get("daily_loss",0)<1 and dd<.10 else 0
    s.update(equity=equity,peak=peak,drawdown=dd,last=stamp,position=target,entry=price,budget=equity*allocation if target else 0)
    return s

def main():
    path=Path("docs/swarm.json")
    d=json.loads(path.read_text()) if path.exists() else {"mode":"independent_paper_only","strategies":{}}
    if d["mode"]!="independent_paper_only": raise ValueError("Invalid mode")
    observations = {}
    diagnostics = {}
    feuch_inputs = {}
    for pair in PAIRS:
        try:
            rows=candles(pair)
            now = int(time.time())
            stamp, h = closed_candles(rows, now, 100)
            last = max((s.get("last", 0) for key, s in d["strategies"].items() if key.startswith(pair + ":")), default=0)
            if stamp < last:
                raise ValueError("Older candles")
            if stamp == last:
                diagnostics[pair] = {"status": "unchanged"}
                continue
            updates = {}
            for rule in RULES:
                key = pair + ":" + ":".join(map(str, rule))
                previous = d["strategies"].get(key, {})
                updates[key] = advance(previous.copy(), stamp, h[-1], signal(h, rule))
            # Additional independent virtual portfolios. The existing baseline stays comparable.
            for rule in RULES:
                for allocation in (.05,.10,.20):
                    key = pair + ":" + ":".join(map(str, rule)) + ":allocation:" + str(allocation)
                    previous = d["strategies"].get(key, {})
                    updates[key] = advance(previous.copy(), stamp, h[-1], signal(h[:-1], rule), allocation=allocation)
            d["strategies"].update(updates)
            observations[pair] = {"data_at": stamp, "collected_at": now, "close": h[-1]}
            feuch_inputs[pair] = (stamp, h)
            diagnostics[pair] = {"status": "ok", "missing_cycles": max(0, (stamp - last) // 3600 - 1) if last else 0}
        except Exception as exc:
            diagnostics[pair] = {"status": "error", "reason": str(exc) if isinstance(exc, ValueError) else type(exc).__name__}
    # Optional paper experiment: never changes the existing strategies or their health.
    lab = d.setdefault("feuchroll", {"version": 1, "name": "Contre-Pied",
       "mode": "paper_only", "initial_eur_per_portfolio": 20, "allocation": .10,
       "fee_per_side": .003, "pairs": {}, "errors": {},
       "limitations": ["Closed hourly price proxy; decisions fill no earlier than the next observed candle",
                       "Independent portfolios; no live orders or promotion"]})
    for pair, (stamp, prices) in feuch_inputs.items():
        try:
            lab["pairs"][pair] = observe_feuchroll(lab["pairs"].get(pair, {}), stamp, prices)
            lab["errors"].pop(pair, None)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            lab["errors"][pair] = type(exc).__name__
    success = record(d, "updated", int(time.time()), observations, diagnostics)
    d.update(errors={pair: asset["reason"] for pair, asset in diagnostics.items() if asset["status"] == "error"},
             initial_per_strategy=20, planned_strategies=len(PAIRS)*len(RULES)*4,
             limitations=["Independent capital; never sum as portfolio","Closed hourly candle proxy, not executable bid/ask","Hypothetical shorts with assumed costs and bounded loss, no verified borrow","No replay of missed cycles; no live orders","Ranking exploratory; no automatic promotion"])
    d["ranking"]=sorted(d["strategies"],key=lambda k:d["strategies"][k].get("equity",20)-20-40*d["strategies"][k].get("drawdown",0),reverse=True)
    save(path, d)
    return success

if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
