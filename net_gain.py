"""Research scoreboard, never an order or portfolio instruction."""
import json
from pathlib import Path
from datetime import datetime, timezone

def lesson(report):
    rows=[]
    for pair, asset in sorted(report.get("assets",{}).items()):
        for name,m in asset.get("spot",{}).items():
            if name in ("cash","buy_hold"): continue
            gain=m["net_return"]*20
            trades=m["executions"]//2
            rows.append({"pair":pair,"strategy":name,"net_eur":round(gain,6),
                         "closed_trades":trades,"drawdown":m["max_drawdown"],
                         "mean_net_eur_per_closed_trade":round(gain/trades,6) if trades else None,
                         "research_candidate":gain>=.01 and trades>=10 and m["max_drawdown"]<=.05})
    rows.sort(key=lambda r:(not r["research_candidate"],-r["net_eur"]))
    return {"mode":"historical_research_only","source_timestamp":report.get("timestamp"),
            "capital_eur":20,"milestones_eur":[20.01,20.10,20.50,21,25,1000],
            "assumed_roundtrip_break_even_pct":100*((1.002*1.001)/(.998*.999)-1),
            "rows":rows,"status":"candidate_for_replication" if any(r["research_candidate"] for r in rows) else "no_credible_candidate",
            "limitations":["Historical independent trials, not cumulative portfolio gains.",
                           "Mean net gain is not a win rate or proof of repeatability.",
                           "Costs assumed by backtest.py; no automatic promotion."]}

def main():
    report=lesson(json.loads(Path("docs/backtest.json").read_text()))
    report["generated_at"]=datetime.now(timezone.utc).isoformat()
    path=Path("docs/net_gain.json")
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,indent=2))
    tmp.replace(path)

if __name__=="__main__": main()
