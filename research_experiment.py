"""Paper research only. Fixed hypothesis, prospective candles, no portfolio writes."""
import json, math, statistics
from pathlib import Path
from datetime import datetime, timezone
from backtest import STRATEGIES, simulate
from historical_lab import candles

def filtered(rule):
    def signal(h):
        returns = [b/a-1 for a,b in zip(h[-21:-1],h[-20:])]
        return statistics.pstdev(returns) <= .015 and rule(h)
    return signal

def evaluate(prices, start, family):
    rule = STRATEGIES[family]
    results = {name:simulate(prices, fn, start=start) for name,fn in {
        "original":rule,"filtered":filtered(rule),"cash":STRATEGIES["cash"],
        "buy_hold":STRATEGIES["buy_hold"]}.items()}
    a,b,c = (results[k] for k in ("filtered","original","cash"))
    passed = (a["net_return"]>max(b["net_return"],c["net_return"])
              and a["max_drawdown"]<=b["max_drawdown"]
              and a["executions"]>=20)
    return {"results":results,"decision":"replicate" if passed else "reject_or_insufficient_trades",
            "validated":False,"threshold_hourly_volatility":.015}

def main():
    queue=Path("docs/cortex_local.json")
    path=Path("docs/experiments.json")
    journal=json.loads(path.read_text()) if path.exists() else {"experiments":[]}
    records=journal["experiments"]
    if queue.exists():
        for h in json.loads(queue.read_text()).get("hypotheses",[]):
            pair,family=h.get("pair"),h.get("family")
            last=h.get("historical_context",{}).get("last_candle")
            if pair not in ("XBTEUR","ETHEUR","SOLEUR") or family not in ("momentum","reversal","breakout") or type(last) is not int:
                continue
            # One pending experiment per pair/family; do not reset its observation window.
            if any(r["pair"]==pair and r["family"]==family and (r["status"]=="pending" or r["cutoff"]==last) for r in records):
                continue
            records.append({"pair":pair,"family":family,"cutoff":last,"status":"pending"})
    for r in records:
        if r["status"]!="pending": continue
        try:
            rows=candles(r["pair"])
            times=[int(row[0]) for row in rows]
            start=next((i for i,t in enumerate(times) if t>r["cutoff"]),len(times))
            if start<20:
                r["status"]="expired_missing_warmup"
                continue
            if len(times)-start<168: continue
            end=start+168
            prices=[float(row[4]) for row in rows[:end]]
            r.update(evaluate(prices,start,r["family"]),status="completed",first=times[start],last=times[end-1])
            r.pop("error",None)
        except Exception as exc:
            r["error"]=type(exc).__name__
    journal.update(mode="research_only",updated=datetime.now(timezone.utc).isoformat(),
                   limitations=["Fixed seven-day prospective window; close-price proxy and assumed costs.",
                                "Repeated experiments may overlap; no automatic promotion."])
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(journal,indent=2))
    tmp.replace(path)

if __name__=="__main__": main()
