"""Read-only evidence coordination. Roles are adapters, not independent AI models."""
import json,time,os
from pathlib import Path
ROLES={
"Radar":("forward",7200),"Sonar":("copy_radar",3600),
"Early Bird":("early_bird",3600),"Sherlock":("net_gain",7200),
"Darwin":("evolution",172800),"Gauss":("quantum_gauss",7200),
"Cortex":("cortex_local",7200),"Copy Hunter":("copy_hunter",7200),
"Sceptique":("prospective_genes",7200),"Comptable":("swarm",7200)}
def report(now,root=Path("docs")):
    from learning_report import build
    learning=build(root,now)
    agents={}
    for role,(source,age) in ROLES.items():
        item={"source":source,"status":"missing","authority":"research_only"}
        try:
            d=json.loads((root/(source+".json")).read_text())
            stamp=d.get("updated",d.get("observed_at"))
            if type(stamp) not in (int,float) or not 0<=now-stamp<=age:
                item["status"]="stale"
            else:
                item.update(status="observed",data_at=stamp,source_status=d.get("status"),errors=d.get("errors",{}))
                if item["errors"] or str(item["source_status"]).startswith("blocked"):
                    item["status"]="blocked"
                if role=="Copy Hunter" and (not d.get("signals") or not d.get("quotes")):
                    item["status"]="blocked"
                if role=="Sonar" and not d.get("rpc_calls"):
                    item["status"]="blocked"
                item["evidence"]={k:d[k] for k in ("signals","quotes","checked_pools","rpc_calls","mode","planned_strategies") if k in d and isinstance(d[k],(int,float,str,bool))}
        except (OSError,ValueError,TypeError,AttributeError):
            pass
        agents[role]=item
    blockers=[r for r,a in agents.items() if a["status"]!="observed"]
    agents["Cerbère"]={"status":"veto","reason":"Research adapters cannot authorize orders","blockers":blockers}
    agents["Concorde"]={"status":"abstain","reason":"No independently validated executable consensus","blockers":blockers}
    for role,item in agents.items():
        item["learning"]=learning["roles"].get(role,{"predictive_skill":"not_evaluated"})
    return {"updated":now,"mode":"research_only","agents":agents,"decision":"abstain","real_orders":False,"paper_orders":False,"automatic_promotion":False}
def remember(report,previous):
    """Bounded observation history; availability is not predictive skill."""
    if previous.get("mode")!="research_memory_only":
        previous={"mode":"research_memory_only","agents":{}}
    for role,item in report["agents"].items():
        history=previous["agents"].setdefault(role,{"observations":[]})
        record={"at":report["updated"],"status":item["status"],"data_at":item.get("data_at"),"source":item.get("source")}
        rows=history["observations"]
        if not rows or record["at"]>rows[-1]["at"]:
            rows.append(record)
        history["observations"]=rows[-168:]
        history["availability_samples"]=sum(x["status"]=="observed" for x in history["observations"])
        evidence=item.get("learning",{})
        history["predictive_skill"]=evidence.get("predictive_skill","not_evaluated")
        history["learning"]=evidence
    return previous
def main():
    p=Path("docs/twelve_geges.json")
    tmp=p.with_suffix(".tmp")
    current=report(int(time.time()))
    tmp.write_text(json.dumps(current,ensure_ascii=False,indent=2))
    os.replace(tmp,p)
    m=Path("docs/twelve_geges_memory.json")
    previous=json.loads(m.read_text()) if m.exists() else {}
    mt=m.with_suffix(".tmp")
    mt.write_text(json.dumps(remember(current,previous),ensure_ascii=False,indent=2))
    os.replace(mt,m)
    from collection import save
    from learning_report import build
    save(Path("docs/learning.json"),build(Path("docs"),current["updated"]))
if __name__=="__main__":main()
