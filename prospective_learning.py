"""Frozen live forecasts and online Brier learning. Research only; never orders."""
import json, math
from pathlib import Path
from collection import save

WINDOWS=(60,120,240)
EXPERTS=tuple(str(w) for w in WINDOWS)+("coinflip",)
MODELS=EXPERTS+("ensemble",)
HORIZON=300
MAX_AGE=90
MIN_REVIEW=30
ETA=2.0
VERSION=1

def new_state():
    return {"version":VERSION,"mode":"prospective_probability_only",
            "source":"Kraken XBT/USD minute close","horizon_seconds":HORIZON,
            "last_origin":None,"updated":None,"rounds":{},
            "expired":0,"scores":{m:{"n":0,"brier_sum":0.0,"correct":0} for m in MODELS},
            "real_orders":False,"paper_orders":False,"automatic_promotion":False}

def load_state(path):
    if not path.exists(): return new_state()
    s=json.loads(path.read_text())
    if (s.get("version")!=VERSION or s.get("mode")!="prospective_probability_only"
            or s.get("horizon_seconds")!=HORIZON or set(s.get("scores",{}))!=set(MODELS)
            or not isinstance(s.get("rounds"),dict)
            or any(s.get(k) is not False for k in ("real_orders","paper_orders","automatic_promotion"))):
        raise ValueError("Invalid prospective ledger; do not reset")
    for v in s["scores"].values():
        if type(v.get("n")) is not int or v["n"]<0 or not math.isfinite(v.get("brier_sum",-1)) or not 0<=v["brier_sum"]<=v["n"]+1e-10:
            raise ValueError("Invalid prospective score")
    return s

def weights(s):
    # Hedge against the always-0.5 baseline; based only on previously resolved rounds.
    losses={m:s["scores"][m]["brier_sum"] for m in EXPERTS}
    floor=min(losses.values())
    raw={m:math.exp(-ETA*(v-floor)) for m,v in losses.items()}
    norm=sum(raw.values())
    return {m:v/norm for m,v in raw.items()}

def advance(s,rows,now,estimate,probability):
    if type(now) is not int or not rows: raise ValueError("Invalid clock or empty candles")
    closes=[int(row[0])+60 for row in rows]
    prices=[float(row[4]) for row in rows]
    if (any(b-a!=60 for a,b in zip(closes,closes[1:])) or closes[-1]>now
        or any(not math.isfinite(p) or p<=0 for p in prices)):
        raise ValueError("Invalid closed candle series")
    prices_by_close=dict(zip(closes,prices))
    origin=closes[-1]
    # Score only immutable, previously issued forecasts, never the historical evaluation sample.
    for key,r in sorted(s["rounds"].items(),key=lambda x:int(x[0])):
        if r["status"]!="pending" or r["target"]>origin: continue
        if not r["origin"]<=r["issued_at"]<r["target"] or r["target"]-r["origin"]!=HORIZON:
            raise ValueError("Invalid frozen forecast timestamps")
        if r["target"] not in prices_by_close:
            r.update(status="expired",resolved_at=now,reason="exact_target_candle_unavailable")
            s["expired"]+=1
            continue
        actual=int(prices_by_close[r["target"]]>r["spot"])
        r.update(status="resolved",resolved_at=now,target_price=prices_by_close[r["target"]],actual_up=actual)
        for m,q in r["forecasts"].items():
            v=s["scores"][m]
            v["n"]+=1
            v["brier_sum"]+=(q-actual)**2
            # 0.5 is an explicit abstention, not an always-up prediction.
            v["correct"]+=int(q!=.5 and int(q>.5)==actual)
    # Only issue on fresh closed data, target remains in the future, no overlapping rounds.
    last=s["last_origin"]
    if (len(prices)>=max(WINDOWS)+1 and 0<=now-origin<=MAX_AGE
            and now<origin+HORIZON and (last is None or origin>=last+HORIZON)):
        q={}
        for w in WINDOWS:
            u,d,p=estimate(prices[-w-1:])
            q[str(w)]=probability(prices[-1],prices[-1],u,d,p,HORIZON//60)
        q["coinflip"]=.5
        if any(not math.isfinite(v) or not 0<=v<=1 for v in q.values()):
            raise ValueError("Invalid forecast")
        w=weights(s)
        q["ensemble"]=sum(q[m]*w[m] for m in EXPERTS)
        s["rounds"][str(origin)]={"origin":origin,"issued_at":now,"target":origin+HORIZON,"spot":prices[-1],
            "forecasts":q,"weights":w,"status":"pending"}
        s["last_origin"]=origin
    # Compact settled rows only, preserving cumulative Brier counters and monotonic last_origin.
    settled=sorted((int(k),k) for k,v in s["rounds"].items() if v["status"]!="pending")
    for _,k in settled[:-2048]: del s["rounds"][k]
    s["updated"]=now
    return s

def summary(s):
    baseline=s["scores"]["coinflip"]
    result={}
    for m,v in s["scores"].items():
        n=v["n"]
        brier=v["brier_sum"]/n if n else None
        result[m]={"resolved":n,"brier":brier,"correct_non_abstaining":v["correct"],
            "status":"collecting" if n<MIN_REVIEW else ("under_review" if brier<.25 else "below_baseline")}
    return {"mode":s["mode"],"updated":s["updated"],"source":s["source"],"horizon_seconds":HORIZON,
            "models":result,"weights_next":weights(s),"resolved_rounds":baseline["n"],
            "pending_rounds":sum(r["status"]=="pending" for r in s["rounds"].values()),"expired_rounds":s["expired"],
            "review_threshold":MIN_REVIEW,"automatic_promotion":False,"real_orders":False,"paper_orders":False,
            "limitations":["Out-of-sample timestamped BTC/USD direction only; no simulated or real trade or economic edge implied",
                "One non-overlapping forecast per eligible collection; missed targets are not interpolated",
                "Adaptive weights use only already resolved Brier evidence, not rolling retrospective rankings",
                "Thirty outcomes are a review threshold, not proof; correlated market outcomes and model selection remain risks"]}

def update_ledger(rows,now,path=Path("docs/gauss_prospective.json")):
    from quantum_gauss import estimate,probability
    state=load_state(path)
    advance(state,rows,now,estimate,probability)
    save(path,state)
    return summary(state)
