"""Role evidence, not availability or claims of profit. All paper/research only."""
import json, math
from pathlib import Path
from prospective_learning import summary,load_state

def read(root,name):
    try:
        d=json.loads((root/(name+".json")).read_text())
        return d if isinstance(d,dict) else {}
    except (OSError,ValueError,TypeError):
        return {}

def finite_number(x):
    return type(x) in (int,float) and math.isfinite(x)

def paper_trials(data,initial=20):
    rows=[]
    for key,v in data.items():
        p=v.get("paper",v)
        eq=p.get("equity"); n=p.get("closed",0); dd=p.get("drawdown")
        if not finite_number(eq) or not finite_number(dd) or type(n) is not int or n<0: continue
        rows.append({"strategy":key,"equity_eur":eq,"net_eur":eq-initial,"closed":n,
                     "drawdown":dd,"research_review":n>=50 and eq>initial and dd<=.10})
    return {"trials":len(rows),"positive_trials":sum(r["net_eur"]>0 for r in rows),"trial_closures":sum(r["closed"] for r in rows),
            "review_candidates":[r for r in rows if r["research_review"]],
            "best":max(rows,key=lambda r:r["net_eur"]) if rows else None,
            "note":"Independent virtual trials; balances must never be added into one portfolio. Review candidates are not validated."}

def build(root=Path("docs"),now=None):
    f=read(root,"forward")
    s=read(root,"swarm")
    d=read(root,"prospective_genes")
    e=read(root,"evolution")
    n=read(root,"net_gain")
    roles={}
    # Actual accounting, not directional model accuracy.
    capital=f.get("treasury",{}).get("capital")
    try: capital=float(capital) if capital is not None else None
    except (ValueError,TypeError): capital=None
    roles["Radar"]={"status":"paper_execution_observed" if finite_number(capital) else "not_evaluated",
        "metric":"realized independent paper ledger","capital_eur":capital,"data_at":f.get("observed_at"),
        "closed":sum(x.get("action")=="close" for x in f.get("events",[])),
        "predictive_skill":"not_evaluated","note":"Accounting result does not measure forecast skill."}
    swarm=paper_trials(s.get("strategies",{}),s.get("initial_per_strategy",20))
    roles["Comptable"]={"status":"paper_trials_observed","metric":"independent paper trials","data_at":s.get("updated"),**swarm,
        "predictive_skill":"not_evaluated"}
    darwin=paper_trials(d.get("trials",{}))
    roles["Darwin"]={"status":"prospective_trials_observed","metric":"frozen prospective genes","data_at":d.get("updated"),**darwin,
        "historical_tested":sum(a.get("tested",0) for a in e.get("assets",{}).values()),
        "predictive_skill":"not_evaluated"}
    roles["Sceptique"]={"status":"validation_review","metric":"prospective candidate review","data_at":d.get("updated"),
        "under_review":len(darwin["review_candidates"]),"rejected":sum(v.get("status")=="rejected" for v in d.get("trials",{}).values()),
        "testing":sum(v.get("status")=="testing" for v in d.get("trials",{}).values()),
        "predictive_skill":"not_evaluated"}
    roles["Sherlock"]={"status":"historical_only","metric":"historical cost-adjusted research","data_at":n.get("generated_at"),
        "research_candidates":sum(r.get("research_candidate") is True for r in n.get("rows",[])),"predictive_skill":"not_evaluated"}
    p=root/"gauss_prospective.json"
    try:
        if p.exists():
            gs=summary(load_state(p));roles["Gauss"]={"status":"prospective_scoring","metric":"Brier loss on frozen future observations",
                "predictive_skill":gs["models"]["ensemble"]["status"],**gs}
        else: raise FileNotFoundError
    except (OSError,ValueError,TypeError,KeyError):
        roles["Gauss"]={"status":"not_evaluated","metric":"No valid prospective ledger yet","predictive_skill":"not_evaluated"}
    for role in ("Sonar","Early Bird","Cortex","Copy Hunter","Cerbère","Concorde"):
        roles[role]={"status":"not_evaluated","predictive_skill":"not_evaluated",
            "metric":"No timestamped outcome-verifiable forecast; do not score availability."}
    return {"mode":"research_learning_only","updated":now,"roles":roles,"real_orders":False,"paper_orders":False,
            "automatic_promotion":False,"note":"Evidence types are distinct; no pooled capital, fictitious results only."}
