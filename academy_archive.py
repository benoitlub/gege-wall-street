"""Public Binance monthly EUR spot archives, for a separate historical audit only.

No authentication, exchange balances, execution, or championship interaction.
"""
import argparse
import calendar
import csv
import hashlib
import io
import json
import math
import re
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

import wall_feuch_academy as academy

ROOT = "https://data.binance.vision/data/spot/monthly/klines"
SYMBOLS = {p: ("BTCEUR" if p == "XBTEUR" else p) for p in academy.PAIRS}
MONTHS = tuple(f"2026-{m:02}" for m in range(1,11))
FIRST_REPORT = Path(__file__).parent / "research/academy/first-report.json"
ARCHIVE_ID = "binance-eur-2026-01-to-10-v1"
ARCHIVE_REPORT = FIRST_REPORT.with_name("binance-archive-report.json")
LIMIT = 2_000_000


def bounds(month):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])",month):
        raise ValueError("invalid month")
    y,m = map(int,month.split("-"))
    begin = int(datetime(y,m,1,tzinfo=timezone.utc).timestamp())
    return begin,begin+calendar.monthrange(y,m)[1]*24*3600


def filename(symbol,month,allowed_symbols=None):
    if symbol not in (SYMBOLS.values() if allowed_symbols is None else allowed_symbols):
        raise ValueError("unexpected symbol")
    bounds(month)
    return f"{symbol}-1h-{month}.zip"


def url_for(symbol,month,allowed_symbols=None):
    return f"{ROOT}/{symbol}/1h/{filename(symbol,month,allowed_symbols)}"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verified_checksum(data, checksum, expected_name):
    fields=checksum.decode("ascii").split()
    if len(fields)!=2 or not re.fullmatch(r"[a-fA-F0-9]{64}",fields[0]) or fields[1]!=expected_name:
        raise ValueError("invalid provider checksum")
    if sha(data)!=fields[0].lower():
        raise ValueError("provider checksum mismatch")
    return fields[0].lower()


def parse_month(data, checksum, symbol, month, allowed_symbols=None):
    name=filename(symbol,month,allowed_symbols)
    digest=verified_checksum(data,checksum,name)
    first,last=bounds(month)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos=archive.infolist()
        if len(infos)!=1 or infos[0].filename!=name[:-4]+".csv" or infos[0].file_size>LIMIT:
            raise ValueError("unexpected archive structure")
        records=list(csv.reader(io.StringIO(archive.read(infos[0]).decode("utf-8"))))
    if len(records)!=(last-first)//3600:
        raise ValueError("missing or extra monthly candle")
    rows=[]
    for i,record in enumerate(records):
        if len(record)!=12:
            raise ValueError("unexpected kline schema")
        t0,t1=int(record[0]),int(record[6])
        t=first+i*3600
        # Binance spot archives since 2025 typically use microseconds; historical
        # milliseconds also accepted only if exact calendar alignment holds.
        if not any(t0==t*unit and t1==(t+3600)*unit-1 for unit in (1000,1_000_000)):
            raise ValueError("wrong, duplicate or unordered candle timestamp")
        o,h,l,c,v=map(float,record[1:6])
        quote,taker_base,taker_quote=map(float,(record[7],record[9],record[10]))
        trades=int(record[8])
        if (not all(math.isfinite(x) for x in (o,h,l,c,v,quote,taker_base,taker_quote))
                or min(o,h,l,c)<=0 or l>min(o,c) or h<max(o,c)
                or min(v,quote,taker_base,taker_quote,trades)<0
                or taker_base>v+1e-8 or taker_quote>quote+1e-8):
            raise ValueError("invalid spot candle")
        rows.append((t,o,h,l,c,v))
    return rows,{"url":url_for(symbol,month,allowed_symbols),"sha256":digest,"candles":len(rows),
                 "first":first,"last_close":last}


def fetch(url):
    with urlopen(Request(url,headers={"User-Agent":"WallFeuchResearch/1"}),timeout=45) as response:
        data=response.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError("archive exceeds size limit")
    return data


def collect(directory):
    """Fetch public ZIP + CHECKSUM pairs, never overwrite a local file."""
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    def one(task):
        symbol,month=task
        name=filename(symbol,month)
        url=url_for(symbol,month)
        for suffix in ("",".CHECKSUM"):
            path=directory/(name+suffix)
            if not path.exists():
                data=fetch(url+suffix)
                with path.open("xb") as f:
                    f.write(data)
        return parse_month((directory/name).read_bytes(),
                           (directory/(name+".CHECKSUM")).read_bytes(),symbol,month)[1]
    with ThreadPoolExecutor(max_workers=6) as pool:
        return list(pool.map(one,((s,m) for s in SYMBOLS.values() for m in MONTHS)))


def load(directory):
    directory=Path(directory)
    series,source={},{}
    for pair,symbol in SYMBOLS.items():
        rows,files=[],[]
        for month in MONTHS:
            name=filename(symbol,month)
            part,meta=parse_month((directory/name).read_bytes(),
                                  (directory/(name+".CHECKSUM")).read_bytes(),symbol,month)
            rows.extend(part)
            files.append(meta)
        if any(b[0]-a[0]!=3600 for a,b in zip(rows,rows[1:])):
            raise ValueError("archive gap")
        series[pair]=rows
        source[pair]={"provider":"Binance public spot monthly klines","symbol":symbol,
                      "candles":len(rows),"first":rows[0][0],"last_close":rows[-1][0]+3600,
                      "files":files}
    return series,source


def reject_overlap(source, reports):
    """All source periods, not only used blocks, must be disjoint from revealed history."""
    first=min(s["first"] for s in source.values())
    last=max(s["last_close"] for s in source.values())
    for report in reports:
        for period in report["source"].values():
            if first<period["last_close"] and period["first"]<last:
                raise ValueError("source overlaps a previously revealed period")


def prepare(directory, previous=(), seed=None):
    series,source=load(directory)
    revealed=[academy.read(FIRST_REPORT),*previous]
    if ARCHIVE_REPORT.exists():
        revealed.append(academy.read(ARCHIVE_REPORT))
    reject_overlap(source,revealed)
    return academy.prepare_series(series,source,bounds(MONTHS[-1])[1],seed=seed,
                                  purpose="older_retrospective_audit")


def historical_grade(blind,key,locked):
    if key.get("purpose")!="older_retrospective_audit":
        raise ValueError("archive purpose not committed")
    report,memory=academy.grade(blind,key,locked)
    report.update(archive_id=ARCHIVE_ID,qualification_eligible=False,
                  archive_usage="retrospective_separate_audit")
    report["limitations"].extend([
        "Older Binance period is disjoint from the Kraken batch but is retrospective, not a fresh prospective qualification.",
        "Same rule thresholds, same six EUR assets, different venue; do not aggregate with Kraken.",
        "Archive lacks historical order book; taker fields are not used in v1 rules.",
        "Monthly checksums verify downloaded files against publisher checksums, not independent market truth."
    ])
    # Do not place results from older history into the shared qualifying memory.
    memory.update(archive_id=ARCHIVE_ID)
    return report,memory


def audit(directory,report):
    """Reproduce aggregate scores and mutate all hidden targets for leakage checks.

    Never writes a new exam result or an eligible lesson.
    """
    series,source=load(directory)
    if source!=report["source"] or report.get("archive_id")!=ARCHIVE_ID:
        raise ValueError("archive manifest mismatch")
    asof=bounds(MONTHS[-1])[1]
    purpose="older_retrospective_audit"
    blind,key=academy.prepare_series(series,source,asof,seed=12026,purpose=purpose)
    future={t for answer in key["answers"].values()
            for t in range(answer["origin"],answer["target"],3600)}
    altered={p:[(r[0],*(v*1.5 for v in r[1:5]),r[5]) if r[0] in future else r
                for r in rows] for p,rows in series.items()}
    changed,changed_key=academy.prepare_series(altered,source,asof,seed=12026,purpose=purpose)
    if blind["exams"]!=changed["exams"] or not all(
            answer["truth"]!=changed_key["answers"][eid]["truth"] for eid,answer in key["answers"].items()):
        raise ValueError("future isolation audit failed")
    replay,memory=academy.grade(blind,key,academy.lock(blind))
    if replay["splits"]!=report["splits"] or memory["lessons"]:
        raise ValueError("aggregate replay mismatch")
    return {"mode":"structural_audit_real_historical_inputs",
            "verified_provider_checksums":sum(len(v["files"]) for v in source.values()),
            "real_candles":sum(len(rows) for rows in series.values()),
            "future_perturbation_exams":len(key["answers"]),
            "all_visible_exams_unchanged":True,"all_targets_changed":True,"reproduced_aggregate_scores":True,
            "note":"Perturbed data are only leakage-test fixtures and never enter the observed scores."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="command",required=True)
    p=subs.add_parser("collect");p.add_argument("raw")
    p=subs.add_parser("prepare");p.add_argument("raw");p.add_argument("blind");p.add_argument("key")
    p.add_argument("--previous-report",action="append",default=[])
    p=subs.add_parser("audit");p.add_argument("raw");p.add_argument("report")
    p=subs.add_parser("grade")
    for x in ("blind","key","locked","report","memory"):p.add_argument(x)
    a=parser.parse_args()
    if a.command=="collect":
        print(json.dumps(collect(a.raw),indent=2))
    elif a.command=="audit":
        print(json.dumps(audit(a.raw,academy.read(a.report)),indent=2))
    elif a.command=="prepare":
        blind,key=prepare(a.raw,[academy.read(p) for p in a.previous_report])
        academy.exclusive(a.key,key)
        academy.exclusive(a.blind,blind)
    else:
        report,memory=historical_grade(academy.read(a.blind),academy.read(a.key),academy.read(a.locked))
        academy.exclusive(a.report,report)
        academy.exclusive(a.memory,memory)


if __name__=="__main__":
    main()
