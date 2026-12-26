"""Diversified, retrospective-only Wall Feuch exam; no execution or capital access."""
import argparse
import collections
import json
import random
import secrets
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import academy_archive as archive
import wall_feuch_academy as a

# Fixed before inspecting historical outcomes, includes several now-delisted markets.
SYMBOLS = tuple(x+"EUR" for x in
    "BTC ETH BNB XRP LINK DOT LTC ADA BCH XLM DOGE EGLD AVAX VET TRX SHIB SOL ICP ATOM NEAR APT SUI PEPE RENDER POL WLD S CHZ UNI ETC OP ARB GRT EOS THETA APE".split())
MONTHS=tuple(f"2025-{m:02}" for m in range(1,13))
START=archive.bounds(MONTHS[0])[0]
END=archive.bounds(MONTHS[-1])[1]
MAX_COHORT=8
MIN_COHORT=3
ARCHIVE_ID="binance-eur-wide-2025-v1"
REPORT=archive.FIRST_REPORT.with_name("wide-2025-report.json")


def filename(symbol,month):
    return archive.filename(symbol,month,SYMBOLS)


def collect(directory):
    """Resumable public-only fetch; unavailable files remain unavailable."""
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    def one(task):
        symbol,month=task
        name=filename(symbol,month)
        url=archive.url_for(symbol,month,SYMBOLS)
        try:
            for suffix in ("",".CHECKSUM"):
                path=directory/(name+suffix)
                if not path.exists():
                    data=archive.fetch(url+suffix)
                    with path.open("xb") as f: f.write(data)
            return name,"downloaded"
        except (OSError,ValueError) as exc:
            return name,type(exc).__name__
    with ThreadPoolExecutor(max_workers=8) as pool:
        return dict(pool.map(one,((s,m) for m in MONTHS for s in SYMBOLS)))


def load(directory,expected=None):
    """Only complete checksum-verified months enter the dataset; record every omission."""
    directory=Path(directory)
    series,source,unavailable={}, {}, []
    for symbol in SYMBOLS:
        rows,files=[],[]
        for month in MONTHS:
            name=filename(symbol,month)
            if expected is not None:
                url=archive.url_for(symbol,month,SYMBOLS)
                expected_files=expected.get(symbol,{}).get("files",[])
                declared=next((x for x in expected_files if x["url"]==url),None)
                if declared is None:
                    continue
            try:
                part,meta=archive.parse_month((directory/name).read_bytes(),
                    (directory/(name+".CHECKSUM")).read_bytes(),symbol,month,SYMBOLS)
            except (OSError,ValueError,TypeError,IndexError,archive.zipfile.BadZipFile) as exc:
                if expected is not None:
                    raise ValueError(f"declared source unavailable: {name}") from exc
                unavailable.append({"symbol":symbol,"month":month,"reason":type(exc).__name__})
                continue
            if expected is not None and meta!=declared:
                raise ValueError(f"declared archive changed: {name}")
            rows.extend(part);files.append(meta)
        if rows:
            series[symbol]={row[0]:row for row in rows}
            source[symbol]={"provider":"Binance public monthly spot klines","symbol":symbol,
              "candles":len(rows),"first":rows[0][0],"last_close":rows[-1][0]+3600,
              "files":files}
    if not series:
        raise ValueError("no verified archives")
    if expected is not None and source!=expected:
        raise ValueError("source manifest mismatch")
    return series,source,unavailable


def cohorts(histories):
    """Partition distinct candidates by past volatility only, at most eight per cohort."""
    ordered=sorted((a.volatility(rows),symbol) for symbol,rows in histories.items()
                   if a.volatility(rows)>0)
    groups=[]
    while ordered:
        low=ordered[0][0]
        n=min(MAX_COHORT,sum(v<=low*4 for v,_ in ordered))
        current,ordered=ordered[:n],ordered[n:]
        if len(current)>=MIN_COHORT:
            groups.append([s for _,s in current])
    return groups


def regime(histories):
    med=a.st.median(rows[-1][4]/rows[0][4]-1 for rows in histories.values())
    return "up" if med>=.01 else "down" if med<=-.01 else "flat"


def wide_prepare(series,source,unavailable,seed=None):
    if set(series)!=set(source) or not set(series)<=set(SYMBOLS):
        raise ValueError("unexpected universe")
    for rows in series.values():
        for t,r in rows.items():
            if (t!=r[0] or t%3600 or not START<=t<END or len(r)!=6
                    or not all(a.math.isfinite(x) for x in r) or min(r[1:5])<=0
                    or r[5]<0 or r[3]>min(r[1],r[4]) or r[2]<max(r[1],r[4])):
                raise ValueError("invalid input candle")
    rng=random.Random(seed) if seed is not None else secrets.SystemRandom()
    n=(END-START)//3600
    span=(n-2*a.LOOKBACK)//3
    exams,answers,blocks=[],{},[]
    skipped={s:0 for s in a.SPLITS}; missing={s:0 for s in a.SPLITS}
    windows={s:0 for s in a.SPLITS}; window_coverage={s:0 for s in a.SPLITS}
    for number,split in enumerate(a.SPLITS):
        start=START+(number*(span+a.LOOKBACK))*3600
        end=start+span*3600
        blocks.append({"split":split,"first":start,"last_close":end})
        for i in range(start,end-(a.LOOKBACK+a.HORIZON)*3600+1,(a.LOOKBACK+a.HORIZON)*3600):
            windows[split]+=1
            visible=range(i,i+a.LOOKBACK*3600,3600)
            future=range(i+a.LOOKBACK*3600,i+(a.LOOKBACK+a.HORIZON)*3600,3600)
            histories={s:[row[t] for t in visible] for s,row in series.items()
                       if all(t in row for t in visible)}
            groups=cohorts(histories)
            if not groups:
                skipped[split]+=1
                continue
            window_had_exam=False
            state=regime(histories)
            for group in groups:
                # The cohort must never be redesigned using missing future bars.
                if any(t not in series[s] for s in group for t in future):
                    missing[split]+=1
                    continue
                group=list(group);rng.shuffle(group)
                eid="e"+format(rng.getrandbits(128),"032x")
                candidates,truth=[],{}
                for s in group:
                    cid="c"+format(rng.getrandbits(128),"032x")
                    candidates.append({"id":cid,"bars":a.normalized(histories[s])})
                    truth[cid]={"pair":s,"return":series[s][future[-1]][4]/histories[s][-1][4]-1}
                ranked=sorted(truth,key=lambda c:truth[c]["return"],reverse=True)
                top,second=(truth[c]["return"] for c in ranked[:2])
                label="no_winner" if top<a.WIN else ("unique" if second<a.WIN and top-second>=a.MARGIN else "ambiguous")
                answers[eid]={"split":split,"label":label,"winner":ranked[0] if label=="unique" else None,
                    "origin":future[0],"target":future[-1]+3600,"truth":truth,"regime":state}
                exams.append({"id":eid,"split":split,"candidates":candidates})
                window_had_exam=True
            window_coverage[split]+=int(window_had_exam)
    if any(not any(e["split"]==s for e in exams) for s in a.SPLITS):
        raise ValueError("no comparable exams in split")
    rng.shuffle(exams)
    key={"version":a.VERSION,"salt":secrets.token_hex(32),"answers":answers,"blocks":blocks,
         "skipped":skipped,"as_of":END,"source":source,"purpose":"older_retrospective_audit",
         "archive_id":ARCHIVE_ID,"unavailable":unavailable,"planned_windows":windows,
         "covered_windows":window_coverage,"missing_target_cohorts":missing}
    return {"version":a.VERSION,"lookback_hours":a.LOOKBACK,"horizon_hours":a.HORIZON,
            "commitment":a.digest(key),"exams":exams},key


def prepare(directory):
    series,source,unavailable=load(directory)
    previous=[a.read(archive.FIRST_REPORT),a.read(archive.ARCHIVE_REPORT)]
    if REPORT.exists(): previous.append(a.read(REPORT))
    archive.reject_overlap(source,previous)
    return wide_prepare(series,source,unavailable)


def grade(blind,key,locked):
    if key.get("archive_id")!=ARCHIVE_ID or key.get("purpose")!="older_retrospective_audit":
        raise ValueError("wrong archive purpose")
    report,memory=a.grade(blind,key,locked)
    report.update(archive_id=ARCHIVE_ID,qualification_eligible=False,
        planned_symbols=list(SYMBOLS),unavailable_months=key["unavailable"],
        planned_windows=key["planned_windows"],covered_windows=key["covered_windows"],
        missing_target_cohorts=key["missing_target_cohorts"],
        regimes={s:dict(collections.Counter(v["regime"] for v in key["answers"].values() if v["split"]==s))
                 for s in a.SPLITS})
    report["regime_labels"]={s:{r:dict(collections.Counter(v["label"] for v in key["answers"].values()
          if v["split"]==s and v["regime"]==r)) for r in ("up","down","flat")} for s in a.SPLITS}
    report["limitations"].extend([
      "Distinct cohorts within one time window are correlated, not independent trials; nominal p-values are diagnostic only.",
      "Only verified complete monthly files used; availability and listing bias remain; no synthetic fill.",
      "Regime labels use median past 24-hour asset performance, not future market returns.",
      "Older separate historical audit, never eligible for promotion or shared qualifying lessons."
    ])
    memory["archive_id"]=ARCHIVE_ID
    return report,memory


def same_aggregate(left,right):
    """Integer counts and labels exact; allow only machine-rounding float differences."""
    if type(left) is not type(right):
        return False
    if isinstance(left,dict):
        return set(left)==set(right) and all(same_aggregate(left[k],right[k]) for k in left)
    if isinstance(left,list):
        return len(left)==len(right) and all(same_aggregate(x,y) for x,y in zip(left,right))
    if isinstance(left,float):
        return a.math.isclose(left,right,rel_tol=1e-12,abs_tol=1e-15)
    return left==right


def audit(directory,report):
    if report.get("archive_id")!=ARCHIVE_ID:
        raise ValueError("unexpected archive report")
    series,source,_=load(directory,expected=report["source"])
    blind,key=wide_prepare(series,source,report["unavailable_months"],seed=12025)
    future={t for answer in key["answers"].values() for t in range(answer["origin"],answer["target"],3600)}
    altered={s:{t:(r[0],*(v*1.5 for v in r[1:5]),r[5]) if t in future else r
                for t,r in rows.items()} for s,rows in series.items()}
    changed,changed_key=wide_prepare(altered,source,report["unavailable_months"],seed=12025)
    if blind["exams"]!=changed["exams"] or not all(
           v["truth"]!=changed_key["answers"][eid]["truth"] for eid,v in key["answers"].items()):
        raise ValueError("future isolation audit failed")
    replay,memory=grade(blind,key,a.lock(blind))
    for field in ("splits","regimes","regime_labels","covered_windows","missing_target_cohorts"):
        if not same_aggregate(replay[field],report[field]):
            raise ValueError("aggregate replay mismatch: "+field)
    if memory["lessons"]:
        raise ValueError("archive unexpectedly qualified")
    return {"mode":"structural_audit_real_historical_inputs",
            "verified_provider_checksums":sum(len(v["files"]) for v in source.values()),
            "real_candles":sum(len(rows) for rows in series.values()),
            "future_perturbation_exams":len(key["answers"]),
            "all_visible_exams_unchanged":True,"all_targets_changed":True,
            "reproduced_aggregate_scores":True,"qualification_eligible":False,
            "note":"Perturbed data are strictly structural fixtures, never market results."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    p=subs.add_parser("collect");p.add_argument("raw")
    p=subs.add_parser("prepare");p.add_argument("raw");p.add_argument("blind");p.add_argument("key")
    p=subs.add_parser("audit");p.add_argument("raw");p.add_argument("report")
    p=subs.add_parser("grade")
    for name in ("blind","key","locked","report","memory"):p.add_argument(name)
    args=parser.parse_args()
    if args.command=="collect":
        print(json.dumps(collect(args.raw),indent=2))
    elif args.command=="audit":
        print(json.dumps(audit(args.raw,a.read(args.report)),indent=2))
    elif args.command=="prepare":
        blind,key=prepare(args.raw)
        a.exclusive(args.key,key);a.exclusive(args.blind,blind)
    else:
        report,memory=grade(a.read(args.blind),a.read(args.key),a.read(args.locked))
        a.exclusive(args.report,report);a.exclusive(args.memory,memory)


if __name__=="__main__":
    main()
