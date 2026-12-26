"""Offline, research-only blind ranking academy. No trading dependencies."""
import argparse
import hashlib
import json
import math
import os
import random
import secrets
import statistics as st
import time
from pathlib import Path
from urllib.request import Request, urlopen

PAIRS = ("XBTEUR", "ETHEUR", "SOLEUR", "XRPEUR", "LINKEUR", "AVAXEUR")
ROLES = ("volume", "breakout", "momentum", "accumulation", "relative_strength", "liquidity")
LOOKBACK, HORIZON, STEP = 24, 24, 3600
VERSION = "wall-feuch-v1"
WIN, MARGIN = .02, .005
MIN_CANDIDATES = 3
MIN_ATTEMPTS = 20
ALPHA = .05 / (len(ROLES) * 2)
SPLITS = ("discovery", "holdout_a", "holdout_b")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def exclusive(path, value):
    """Refuse overwrites; operator still controls filesystem (not a trusted timestamp)."""
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write("\n")


def validate_rows(payload, as_of):
    if payload.get("error"):
        raise ValueError("provider error")
    series = [v for k, v in payload["result"].items() if k != "last"]
    if len(series) != 1 or len(series[0]) < 2:
        raise ValueError("expected exactly one OHLC series")
    # Kraken's final row is explicitly uncommitted, even if its timestamp looks old.
    rows = []
    for r in series[0][:-1]:
        t = int(r[0])
        o, h, l, c, _, v = map(float, r[1:7])
        if (t % STEP or t + STEP > as_of or not all(math.isfinite(x) for x in (o,h,l,c,v))
                or min(o,h,l,c) <= 0 or v < 0 or l > min(o,c) or h < max(o,c)):
            raise ValueError("invalid or future candle")
        rows.append((t,o,h,l,c,v))
    if any(b[0]-a[0] != STEP for a,b in zip(rows, rows[1:])):
        raise ValueError("gap, duplicate or unordered candle")
    return rows


def collect(directory, as_of):
    """Explicit, unauthenticated GETs only; original responses are kept privately."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False, mode=0o700)
    for pair in PAIRS:
        url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=60"
        with urlopen(Request(url, headers={"User-Agent":"WallFeuchResearch/1"}), timeout=25) as f:
            payload = json.load(f)
        validate_rows(payload, as_of)
        exclusive(directory / (pair+".json"), payload)


def normalized(rows):
    anchor = rows[0][1]
    avg_volume = st.mean(r[5] for r in rows)
    # No absolute price, timestamp, symbol or absolute volume in the exam.
    return [[round(r[i]/anchor, 8) for i in range(1,5)] +
            [round(r[5]/avg_volume, 8) if avg_volume > 0 else None] for r in rows]


def volatility(rows):
    return st.pstdev(math.log(b[4]/a[4]) for a,b in zip(rows, rows[1:]))


def comparable(histories):
    """Largest cohort with trailing volatility within factor four, using only past."""
    ordered = sorted((volatility(r), p) for p,r in histories.items() if volatility(r)>0)
    groups = [[p for v,p in ordered if low <= v <= low*4] for low,_ in ordered]
    return sorted(max(groups, key=len, default=[]))


def prepare(payloads, as_of, seed=None, not_before=None):
    if set(payloads) != set(PAIRS):
        raise ValueError("incomplete or unexpected fixed universe")
    series = {p: validate_rows(payload, as_of) for p,payload in payloads.items()}
    source = {p:{"sha256_canonical_json":digest(payloads[p]),"candles":len(series[p]),
                 "first":series[p][0][0],"last_close":series[p][-1][0]+STEP} for p in PAIRS}
    return prepare_series(series, source, as_of, seed=seed, not_before=not_before)


def prepare_series(series, source, as_of, seed=None, not_before=None, purpose=None):
    """Common exam engine for strictly validated provider-specific series."""
    if set(series) != set(PAIRS) or set(source) != set(PAIRS):
        raise ValueError("incomplete or unexpected fixed universe")
    for rows in series.values():
        if not rows or any(len(r)!=6 or r[0]%STEP or r[0]+STEP>as_of
                           or not all(math.isfinite(x) for x in r)
                           or min(r[1:5])<=0 or r[5]<0
                           or r[3]>min(r[1],r[4]) or r[2]<max(r[1],r[4])
                           for r in rows):
            raise ValueError("invalid or future candle")
        if any(b[0]-a[0]!=STEP for a,b in zip(rows,rows[1:])):
            raise ValueError("gap, duplicate or unordered candle")
    common = sorted(set.intersection(*(set(r[0] for r in rows) for rows in series.values())))
    if not_before is not None:
        common = [t for t in common if t >= not_before]
    if len(common) < 3*(LOOKBACK+HORIZON) + 2*LOOKBACK:
        raise ValueError("insufficient common history for three purged blocks")
    if any(b-a != STEP for a,b in zip(common, common[1:])):
        raise ValueError("common history has a gap")
    by_time = {p:{r[0]:r for r in rows} for p,rows in series.items()}
    # Partitions are fixed by chronology, with a full lookback embargo between them.
    span = (len(common)-2*LOOKBACK)//3
    rng = random.Random(seed) if seed is not None else secrets.SystemRandom()
    exams, answers, blocks = [], {}, []
    skipped = {s:0 for s in SPLITS}
    for number, split in enumerate(SPLITS):
        start = number*(span+LOOKBACK)
        end = start+span
        blocks.append({"split":split,"first":common[start],"last_close":common[end-1]+STEP})
        for i in range(start, end-LOOKBACK-HORIZON+1, LOOKBACK+HORIZON):
            past, future = common[i:i+LOOKBACK], common[i+LOOKBACK:i+LOOKBACK+HORIZON]
            histories = {p:[by_time[p][t] for t in past] for p in PAIRS}
            cohort = comparable(histories)
            if len(cohort)<MIN_CANDIDATES:
                skipped[split]+=1
                continue
            rng.shuffle(cohort)
            eid = "e"+format(rng.getrandbits(128), "032x")
            candidates, truth = [], {}
            for p in cohort:
                cid = "c"+format(rng.getrandbits(128), "032x")
                candidates.append({"id":cid,"bars":normalized(histories[p])})
                # Future rows entirely disjoint from the visible history.
                truth[cid] = {"pair":p,"return":by_time[p][future[-1]][4]/histories[p][-1][4]-1}
            ranked = sorted(truth, key=lambda c:truth[c]["return"], reverse=True)
            top, second = (truth[c]["return"] for c in ranked[:2])
            label = "no_winner" if top < WIN else (
                "unique" if second < WIN and top-second >= MARGIN else "ambiguous")
            answers[eid] = {"split":split,"label":label,"winner":ranked[0] if label=="unique" else None,
                            "origin":past[-1]+STEP,"target":future[-1]+STEP,"truth":truth}
            exams.append({"id":eid,"split":split,"candidates":candidates})
    if any(not any(e["split"]==s for e in exams) for s in SPLITS):
        raise ValueError("no comparable exam in at least one split")
    rng.shuffle(exams)
    key = {"version":VERSION,"salt":secrets.token_hex(32),"answers":answers,
           "blocks":blocks,"skipped":skipped,"as_of":as_of,
           "source":source}
    if purpose is not None:
        key["purpose"] = purpose
    blind = {"version":VERSION,"lookback_hours":LOOKBACK,"horizon_hours":HORIZON,
             "commitment":digest(key),"exams":exams}
    return blind,key


def signals(bars):
    """Six predeclared specialties; volume is normalized, order-book data absent."""
    closes = [r[3] for r in bars]
    vols = [r[4] for r in bars]
    returns = [b/a-1 for a,b in zip(closes,closes[1:])]
    momentum = closes[-1]/closes[-7]-1
    compression = (max(r[1] for r in bars[-12:])-min(r[2] for r in bars[-12:]))/closes[-1]
    old = max(r[1] for r in bars[:-6])
    score = {"volume":None,"breakout":(closes[-1]/old-1)-compression,
             "momentum":momentum-st.mean(returns[:-6])*6,
             "accumulation":None,"relative_strength":closes[-1]/closes[0]-1,"liquidity":None}
    if all(v is not None for v in vols) and st.mean(vols[:-6]) > 0:
        score["volume"] = st.mean(vols[-6:])/st.mean(vols[:-6])-1
        score["accumulation"] = sum(v*(c-o)/(h-l) if h>l else 0
                                    for (o,h,l,c,_),v in zip(bars[-12:],vols[-12:]))/12
    return score


THRESHOLDS = {"volume":(.3,.15),"breakout":(0,.005),"momentum":(.005,.003),
              "accumulation":(.10,.05),"relative_strength":(.005,.003)}


def predictions(blind):
    """Blind-only input. No imports from championship or key reader."""
    if blind["version"] != VERSION:
        raise ValueError("protocol mismatch")
    if set(blind) != {"version","lookback_hours","horizon_hours","commitment","exams"}:
        raise ValueError("unexpected blind fields")
    if blind["lookback_hours"]!=LOOKBACK or blind["horizon_hours"]!=HORIZON:
        raise ValueError("unexpected exam horizon")
    result = {}
    for exam in blind["exams"]:
        if set(exam)!={"id","split","candidates"} or exam["id"] in result or exam["split"] not in SPLITS:
            raise ValueError("unexpected exam fields")
        ids=set()
        for candidate in exam["candidates"]:
            if set(candidate)!={"id","bars"} or candidate["id"] in ids or len(candidate["bars"])!=LOOKBACK:
                raise ValueError("unexpected candidate fields or horizon")
            ids.add(candidate["id"])
            if any(len(bar)!=5 for bar in candidate["bars"]):
                raise ValueError("unexpected candle fields")
        if len(ids)<MIN_CANDIDATES:
            raise ValueError("insufficient candidates")
        scores = {c["id"]:signals(c["bars"]) for c in exam["candidates"]}
        peers = st.median(s["relative_strength"] for s in scores.values())
        for s in scores.values():
            s["relative_strength"] -= peers
        picks = {}
        for role in ROLES:
            values = [(s[role], c) for c,s in scores.items() if s[role] is not None]
            values.sort(reverse=True)
            pick, reason = None, "insufficient_evidence"
            if role=="liquidity":
                reason = "missing_historical_order_book"
            elif len(values)==len(scores) and len(values)>=MIN_CANDIDATES:
                floor, gap = THRESHOLDS[role]
                if values[0][0]>=floor and values[0][0]-values[1][0]>=gap:
                    pick,reason=values[0][1],"threshold_passed"
            picks[role] = {"pick":pick,"reason":reason}
        result[exam["id"]] = picks
    return result


def lock(blind):
    body = {"version":VERSION,"blind_hash":digest(blind),"predictions":predictions(blind),
            "locked_at":int(time.time()),"rules_hash":digest(THRESHOLDS)}
    return {"body":body,"sha256":digest(body)}


def chance_tail(probabilities, hits):
    """Exact Poisson-binomial tail under independent uniform selections."""
    dist = [1.]
    for p in probabilities:
        new = [0.]*(len(dist)+1)
        for i,v in enumerate(dist):
            new[i]+=v*(1-p)
            new[i+1]+=v*p
        dist=new
    return min(1.,sum(dist[hits:]))


def wilson(hits,n):
    if not n:
        return None
    z=1.959963984540054
    p=hits/n
    center=(p+z*z/(2*n))/(1+z*z/n)
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [max(0.,center-half),min(1.,center+half)]


def grade(blind,key,locked):
    body=locked["body"]
    if (digest(key)!=blind["commitment"] or digest(body)!=locked["sha256"]
            or body["blind_hash"]!=digest(blind) or body["version"]!=VERSION
            or body["rules_hash"]!=digest(THRESHOLDS)
            or body["predictions"]!=predictions(blind)):
        raise ValueError("commitment or locked predictions mismatch")
    if set(key["answers"]) != {e["id"] for e in blind["exams"]}:
        raise ValueError("answer set mismatch")
    report={"mode":"offline_historical_research_only","version":VERSION,
            "real_orders":False,"paper_orders":False,"automatic_promotion":False,
            "source":key["source"],"blocks":key["blocks"],"skipped_incomparable":key["skipped"],
            "blind_commitment":blind["commitment"],"prediction_commitment":locked["sha256"],
            "candidate_counts":sorted(len(e["candidates"]) for e in blind["exams"]),
            "limitations":["Fixed small EUR crypto universe; not 100 charts, stocks or microcaps.",
                           "Hourly close-to-close labels, not executable trades or net returns.",
                           "Disjoint windows, but market serial dependence can invalidate nominal p-values.",
                           "Conditional winner test; no-winner false picks tracked separately.",
                           "No historical order book: liquidity must abstain. Accumulation is a candle proxy.",
                           "No external timestamp or adversarial isolation; historical recognition remains possible."],
            "splits":{}}
    memory={"mode":"validated_research_memory_only","version":VERSION,"lessons":[],
            "automatic_promotion":False,"evidence_commitment":locked["sha256"]}
    for split in SPLITS:
        exams=[e for e in blind["exams"] if e["split"]==split]
        labels=[key["answers"][e["id"]]["label"] for e in exams]
        out={"exams":len(exams),"unique":labels.count("unique"),"no_winner":labels.count("no_winner"),
             "ambiguous":labels.count("ambiguous"),"roles":{}}
        for role in ROLES:
            attempts=hits=false_picks=all_picks=0
            probabilities=[]
            for e in exams:
                a=key["answers"][e["id"]]
                if a["split"]!=split or set(a["truth"])!={c["id"] for c in e["candidates"]}:
                    raise ValueError("candidate mismatch")
                pick=body["predictions"][e["id"]][role]["pick"]
                if pick is None:
                    continue
                all_picks+=1
                if a["label"]=="unique":
                    attempts+=1
                    hits+=int(pick==a["winner"])
                    probabilities.append(1/len(e["candidates"]))
                elif a["label"]=="no_winner":
                    false_picks+=1
            p=chance_tail(probabilities,hits) if attempts else None
            out["roles"][role]={"picks":all_picks,"abstentions":len(exams)-all_picks,
                "unique_attempts":attempts,"hits":hits,"chance_expected_hits":sum(probabilities),
                "conditional_accuracy":hits/attempts if attempts else None,"wilson_95_nominal":wilson(hits,attempts),
                "p_nominal":p,"false_picks_no_winner":false_picks,
                "coverage_unique":attempts/out["unique"] if out["unique"] else None,
                "passes":bool(attempts>=MIN_ATTEMPTS and p is not None and p<=ALPHA
                              and attempts>=out["unique"]*.25 and out["no_winner"]>=10
                              and false_picks/out["no_winner"]<=.10)}
        report["splits"][split]=out
    for role in ROLES:
        if all(report["splits"][s]["roles"][role]["passes"] for s in SPLITS[1:]):
            memory["lessons"].append({"role":role,"hypothesis":"fixed blind ranking rule",
                "status":"replicated_historical_only","evidence":{s:report["splits"][s]["roles"][role] for s in SPLITS[1:]}})
    if key.get("purpose") == "older_retrospective_audit":
        report.update(qualification_eligible=False,historical_gate_candidates=memory["lessons"])
        memory.update(lessons=[],qualification_eligible=False,reason="older retrospective audit only")
    return report,memory


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    p=subs.add_parser("collect"); p.add_argument("raw"); p.add_argument("--as-of",type=int,required=True)
    p=subs.add_parser("prepare"); p.add_argument("raw"); p.add_argument("blind"); p.add_argument("key"); p.add_argument("--as-of",type=int,required=True)
    p.add_argument("--after-report",action="append",default=[],help="exclude periods already revealed in additional reports")
    p=subs.add_parser("lock"); p.add_argument("blind"); p.add_argument("locked")
    p=subs.add_parser("grade")
    for x in ("blind","key","locked","report","memory"): p.add_argument(x)
    a=parser.parse_args()
    if a.command=="collect":
        collect(a.raw,a.as_of)
    elif a.command=="prepare":
        previous = [Path(__file__).parent/"research/academy/first-report.json"]
        previous.extend(Path(path) for path in a.after_report)
        # Even overlapping collection windows cannot silently resit the published batch.
        cutoff = max(b["last_close"] for path in previous for b in read(path)["blocks"])
        blind,key=prepare({p:read(Path(a.raw)/(p+".json")) for p in PAIRS},a.as_of,not_before=cutoff)
        exclusive(a.key,key)
        exclusive(a.blind,blind)
    elif a.command=="lock":
        exclusive(a.locked,lock(read(a.blind)))
    else:
        report,memory=grade(read(a.blind),read(a.key),read(a.locked))
        exclusive(a.report,report)
        exclusive(a.memory,memory)


if __name__=="__main__":
    main()
