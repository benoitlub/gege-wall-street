"""Extensible paper desk. Strategy proposals never grant execution authority."""
import hashlib,json,math
from decimal import Decimal
from guardian import budget,daily_block
VERSION=1
def digest(ticket):
    return hashlib.sha256(json.dumps(ticket,sort_keys=True,allow_nan=False).encode()).hexdigest()
def scout(observations,pairs):
    if any(p not in observations or "error" in observations[p] for p in pairs):return None
    pair=max(pairs,key=lambda p:observations[p]["score"])
    return pair if observations[pair]["signal"]==1 else None
def analyst(pair,q):
    return {"pair":pair,"strategy":"adaptive_v1","score":q["score"],"signal":q["signal"],"bid":q["bid"],"ask":q["ask"],"invalidation":"trend reverses or quote fails","opposing_evidence":"spread, fees, short observation horizon"}
def skeptic(a):
    values=[a[k] for k in ("score","bid","ask")]
    if not all(math.isfinite(v) for v in values):return False
    return a["signal"]==1 and 0<a["bid"]<=a["ask"] and a["score"]>.01 and (a["ask"]-a["bid"])/a["ask"]<=.003
def risk(state,stamp):
    t=state["treasury"];capital=Decimal(t["capital"])
    if t["halted"] or capital<10 or Decimal(t["deficit"])>=2 or daily_block(state["events"],stamp) or state.get("position"):return 0.
    return float(budget(capital))
def authorize(state,observations,pairs,stamp):
    audit={"version":VERSION,"timestamp":stamp,"mode":"paper_only","decision":"reject","stages":[]}
    pair=scout(observations,pairs)
    audit["stages"].append({"role":"Scout","passed":pair is not None})
    if pair is None:return audit
    a=analyst(pair,observations[pair]);audit["analysis"]=a
    audit["stages"].append({"role":"Analyst","passed":True})
    passed=skeptic(a);audit["stages"].append({"role":"Sceptik","passed":passed})
    if not passed:return audit
    size=risk(state,stamp);audit["stages"].append({"role":"Guardian","passed":size>0})
    if size<=0:return audit
    ticket={"version":VERSION,"mode":"paper_only","pair":pair,"price":a["ask"],"budget":size,"timestamp":stamp,"signal":1}
    audit.update(decision="approved",ticket=ticket,digest=digest(ticket))
    return audit
def execute(audit,state,stamp,step):
    t=audit.get("ticket",{})
    if audit.get("decision")!="approved" or [s["role"] for s in audit["stages"]]!=["Scout","Analyst","Sceptik","Guardian"] or not all(s["passed"] for s in audit["stages"]):return False
    if t.get("version")!=VERSION or t.get("mode")!="paper_only" or t.get("timestamp")!=stamp or stamp<=state.get("last",0) or digest(t)!=audit["digest"] or t["budget"]!=risk(state,stamp) or t["budget"]<=0:return False
    step(state,stamp,t["price"],t["signal"],t["pair"])
    return True
