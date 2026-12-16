"""Frozen prospective experiments, no main portfolio access."""
import json,time,os,math
from pathlib import Path
from evolution import SPACE,target
from swarm import PAIRS,advance
from historical_lab import candles

def enroll(report,state,now):
    if report.get("mode")!="research_coordination_only" or not 0<=now-report.get("updated",0)<=7200:return
    for c in report.get("candidates",[]):
        if c.get("source")!="Darwin" or c.get("status") not in ("requires_fresh_prospective_test","exploratory_prospective_test"):continue
        pair=c.get("pair");g=tuple(c.get("genome",[]))
        if pair not in PAIRS or g not in SPACE:continue
        key=pair+":"+":".join(map(str,g))
        if key not in state and len(state)<60:state[key]={"pair":pair,"genome":list(g),"enrolled":now,"paper":{},"status":"testing","events":[]}
def tick(trial,stamp,prices):
    if trial["status"]!="testing" or stamp<=trial["enrolled"] or stamp<=trial["paper"].get("last",0):return
    s=trial["paper"];before=s.get("closed",0)
    # Previous candle determines signal; next closed candle is a fill proxy.
    decision=target(prices[:-1],tuple(trial["genome"]))
    if before>=49 and s.get("position",0):decision=0
    advance(s,stamp,prices[-1],decision)
    if s.get("closed",0)>before:trial["events"].append({"time":stamp,"net":s["last_net"],"equity":s["equity"]})
    if s.get("drawdown",0)>=.1:trial["status"]="rejected_drawdown"
    elif s.get("closed",0)>=50:trial["status"]="review_required" if s["equity"]>20 and s["equity"]-20-40*s["drawdown"]>0 else "rejected_no_edge"
def main():
    p=Path("docs/prospective_genes.json");d=json.loads(p.read_text()) if p.exists() else {"mode":"independent_paper_only","trials":{}}
    if d["mode"]!="independent_paper_only":raise ValueError("Invalid mode")
    now=int(time.time());source=Path("docs/concorde.json")
    if source.exists():enroll(json.loads(source.read_text()),d["trials"],now)
    errors={}
    for pair in PAIRS:
        active=[t for t in d["trials"].values() if t["pair"]==pair and t["status"]=="testing"]
        if not active:continue
        try:
            rows=candles(pair);stamp=int(rows[-1][0])+3600;prices=[float(r[4]) for r in rows]
            if not 0<=now-stamp<=10800 or len(prices)<65 or any(not math.isfinite(x) or x<=0 for x in prices):raise ValueError("Invalid candles")
            for t in active:tick(t,stamp,prices)
        except Exception as e:errors[pair]=type(e).__name__
    d.update(updated=now,errors=errors,limitations=["Frozen genomes; rejected trials retained and not restarted","50 closures is a review threshold, not proof","Hourly close proxy and hypothetical shorts","No automatic promotion or real orders"])
    tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(d,indent=2));os.replace(tmp,p)
if __name__=="__main__":main()
