"""Concorde: evidence-based research coordination, never execution."""
import json,time,os
from pathlib import Path
def load(name,now,max_age):
    try:
        d=json.loads(Path("docs/"+name+".json").read_text())
        stamp=d.get("updated",d.get("observed_at"))
        if not isinstance(stamp,(int,float)) or not 0<=now-stamp<=max_age:return {}, "stale"
        return d,"fresh"
    except (OSError,ValueError,TypeError):return {},"missing"
def coordinate(now):
    sources={};data={}
    for name,age in (("forward",7200),("swarm",7200),("evolution",172800),("copy_radar",3600),("copy_memory",3600),("copy_hunter",7200),("quantum_gauss",7200)):
        data[name],sources[name]=load(name,now,age)
    tasks=[];candidates=[]
    def task(owner,reason):tasks.append({"owner":owner,"reason":reason})
    for name,status in sources.items():
        if status!="fresh":task(name,status+"_report")
    radar=data["copy_radar"];memory=data["copy_memory"];hunter=data["copy_hunter"];quantum=data["quantum_gauss"]
    if radar.get("errors"):task("Observer","repair_public_rpc_collection")
    if not memory.get("qualified_leaders"):task("Memory","verified_complete_wallet_history_required")
    if not hunter.get("signals") or not hunter.get("quotes"):task("Copy Hunter","verified_timestamped_signal_and_quote_feed_required")
    if quantum.get("status")=="completed":
        for name,m in quantum.get("models",{}).items():
            if m.get("predictions",0)>=100 and m.get("beats_coinflip") is True:candidates.append({"source":"Quantum Gauss","model":name,"status":"calibration_research_only","brier":m["brier"]})
    task("Quantum Gauss","exact_settlement_reference_and_contract_quotes_required")
    from learning_report import build
    learning=build(Path("docs"),now)
    gauss=learning["roles"]["Gauss"]
    ensemble=gauss.get("models",{}).get("ensemble",{})
    if ensemble.get("status")=="under_review":
        candidates.append({"source":"Gauss prospective ensemble","status":"future_evidence_review_only",
                           "resolved":ensemble["resolved"],"brier":ensemble["brier"]})
    else:
        task("Gauss","continue_frozen_forecasts_no_promotion")
    for role in ("Darwin","Comptable"):
        for review in learning["roles"][role].get("review_candidates",[]):
            candidates.append({"source":role,"strategy":review["strategy"],"status":"independent_paper_review_only",
                               "net_eur":review["net_eur"],"closed":review["closed"]})
    for pair,a in data["evolution"].get("assets",{}).items():
        if isinstance(a.get("genome"), list):
            candidates.append({"source":"Darwin","pair":pair,"genome":a["genome"],"status":"requires_fresh_prospective_test" if a.get("candidate") is True else "exploratory_prospective_test"})
    for key,s in data["swarm"].get("strategies",{}).items():
        if s.get("closed",0)>=50 and s.get("equity",0)>20 and s.get("drawdown",1)<=.1:candidates.append({"source":"Swarm","strategy":key,"status":"requires_independent_validation"})
    return {"mode":"research_coordination_only","updated":now,"sources":sources,"tasks":tasks,"candidates":candidates,"guardian":{"automatic_promotion":False,"real_orders":False},"limitations":["Tasks are recommendations, not executed assignments","No combined portfolio or pooled experimental capital"]}
def main():
    p=Path("docs/concorde.json");tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(coordinate(int(time.time())),indent=2));os.replace(tmp,p)
if __name__=="__main__":main()
