"""Read-only attribution of frozen Gauss forecasts by prior market regime."""
import json, math
from pathlib import Path
from quantum_gauss import collect
from prospective_learning import load_state

def classify(prices):
    if len(prices)!=61 or any(not math.isfinite(p) or p<=0 for p in prices): raise ValueError("Invalid history")
    change=math.log(prices[-1]/prices[0])
    volatility=math.sqrt(sum(math.log(b/a)**2 for a,b in zip(prices,prices[1:])))
    if volatility>=.015: return "volatile"
    if change>.003: return "up"
    if change<-.003: return "down"
    return "range"

def evaluate(state,rows):
    prices={int(r[0])+60:float(r[4]) for r in rows}
    groups={};missing=0
    for r in state["rounds"].values():
        if r["status"]!="resolved":continue
        origin=r["origin"]
        history=[prices.get(origin-i*60) for i in range(60,-1,-1)]
        if any(p is None for p in history):missing+=1;continue
        if not math.isclose(history[-1],r["spot"],rel_tol=1e-9):missing+=1;continue
        regime=classify(history)
        group=groups.setdefault(regime,{"rounds":0,"models":{}})
        group["rounds"]+=1
        for model,q in r["forecasts"].items():
            m=group["models"].setdefault(model,{"sum":0.,"n":0})
            m["sum"]+=(q-r["actual_up"])**2;m["n"]+=1
    for group in groups.values():
        for m in group["models"].values():m["brier"]=m["sum"]/m["n"]
    return {"mode":"research_attribution_only","groups":groups,"missing_history":missing,"automatic_promotion":False,"limitations":["Only resolved frozen forecasts with available origin history","Fixed exploratory regime thresholds","No trading returns or causal proof"]}

if __name__=="__main__":
    report=evaluate(load_state(Path("docs/gauss_prospective.json")),collect())
    Path("docs/regime_exam.json").write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
