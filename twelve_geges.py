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
    return {"updated":now,"mode":"research_only","agents":agents,"decision":"abstain","real_orders":False,"paper_orders":False,"automatic_promotion":False}
def main():
    p=Path("docs/twelve_geges.json")
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(report(int(time.time())),ensure_ascii=False,indent=2))
    os.replace(tmp,p)
if __name__=="__main__":main()
