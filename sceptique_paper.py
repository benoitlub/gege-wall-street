"""Independent prospective paper ledger. No broker or network access."""
import json
import math
from pathlib import Path

FEE = .003

def advance(state, forward):
    if forward.get("mode") != "paper_only" or forward.get("treasury", {}).get("real_money") is not False:
        raise ValueError("unverified paper source")
    if forward.get("collection", {}).get("status") != "ok":
        return state
    stamp = forward["observed_at"]
    if stamp <= state.get("updated", 0):
        return state
    quotes = forward.get("observations", {})
    def quote(pair):
        q = quotes.get(pair, {})
        bid, ask = q.get("bid", 0), q.get("ask", 0)
        if q.get("data_at") != stamp or not all(isinstance(x, (int,float)) and math.isfinite(x) for x in (bid,ask)) or not 0 < bid <= ask:
            return None
        return bid, ask
    p = state.get("position")
    if p:
        q = quote(p["pair"])
        if not q:
            return state
        bid, ask = q
        long_net = p["long"] * (bid / p["ask"] * (1-FEE) - (1+FEE))
        short_net = p["short"] * ((1-FEE) - ask / p["bid"] * (1+FEE))
        net = max(-p["long"]-p["short"], long_net+short_net)
        state["capital"] += net
        state["events"].append({"time":stamp,"action":"close","net":net,"capital":state["capital"],"pair":p["pair"]})
        state["position"] = None
    # Only use a fresh Forward entry, never replay historical entries.
    entries = [e for e in forward.get("events", []) if e.get("timestamp")==stamp and e.get("action")=="open"]
    if entries:
        pair = entries[-1]["pair"]
        q = quote(pair)
        shadow = forward.get("shadow_skeptic", {})
        review = shadow.get("entries", {}).get(pair, {}) if shadow.get("timestamp")==stamp else {}
        score = quotes.get(pair, {}).get("score", 0)
        if q and isinstance(score,(int,float)) and math.isfinite(score) and state["capital"]>0:
            bid, ask = q
            cost = (ask-bid)/ask+2*FEE
            # Fixed experimental heuristic, not a calibrated forecast.
            strength = min(1., max(0., (abs(score)-cost)/.03))
            budget = state["capital"] * strength / (1+FEE)
            verdict = review.get("verdict")
            if verdict == "PASS":
                long, short = budget*.75, budget*.25
            elif verdict == "SKIP" and review.get("reason") == "trend_score_below_existing_desk_minimum":
                long, short = 0., budget
            else:
                long, short = 0., 0.
            if long+short > 0:
                state["position"] = {"pair":pair,"bid":bid,"ask":ask,"long":long,"short":short,"opened":stamp}
                state["events"].append({"time":stamp,"action":"open",**state["position"],"verdict":verdict})
    state["updated"] = stamp
    state["cash_benchmark"] = 20.
    return state

def initial():
    return {"mode":"independent_paper_only","real_orders":False,"automatic_promotion":False,"capital":20.,"cash_benchmark":20.,"updated":0,"position":None,"events":[],"limitations":["Hypothetical fully collateralized inverse exposure, not executable spot short","Loss capped at allocated collateral by simulation convention; no liquidation model","Fixed allocation heuristic, not learned skill","Realized capital excludes open position valuation"]}

if __name__ == "__main__":
    path = Path("docs/sceptique_paper.json")
    state = json.loads(path.read_text()) if path.exists() else initial()
    result = advance(state,json.loads(Path("docs/forward.json").read_text()))
    path.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
