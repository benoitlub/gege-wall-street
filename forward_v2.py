"""Isolated Forward V2 research. No private APIs, orders or existing ledger writes."""
import argparse
import gzip
import hashlib
import json
import math
import statistics
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_DOWN
from pathlib import Path

PAIRS = ("XBTEUR", "ETHEUR", "SOLEUR")
RULES = ("legacy", "breakout", "rebound")
FEE = .003
ASSUMED_SPREAD = .001  # full round-trip proxy for historical candle data
ASSUMED_SLIP = .001   # per side
MIN_SAMPLE = 30
MAX_QUOTE_AGE = 180
MAX_CANDLE_AGE = 5400
MAX_GAP = 5400
ACADEMY_COMMIT = "e07584f873358063a7441e804ad83bc5332ce041"
ARCHIVE_BLOB = "3afd0114e28fe9d1502da78126fa18dc8bfa57ad"


def finite(x):
    return type(x) in (int, float) and math.isfinite(x)


def signal(rule, closes):
    if len(closes) < 21: return False
    if rule == "legacy":
        return statistics.mean(closes[-5:]) > 1.01 * statistics.mean(closes[-20:])
    if rule == "breakout":
        return closes[-1] > max(closes[-21:-1])
    if rule == "rebound":
        m = statistics.mean(closes[-20:-1])
        return closes[-2] < .99*m and closes[-1] > closes[-2] and closes[-1] < m
    raise ValueError("unregistered rule")


def ewma(closes):
    returns = [math.log(b/a) for a,b in zip(closes, closes[1:])]
    if not returns: raise ValueError("insufficient returns")
    var = returns[0]**2
    for r in returns[1:]:
        var = .94*var + .06*r*r
    return math.sqrt(var)


def net_ratio(entry, exit, spread=ASSUMED_SPREAD, slip=ASSUMED_SLIP, fee=FEE):
    # Candle proxy: buy above next open, sell below next close. Not actual fills.
    return (exit*(1-spread/2)*(1-slip)*(1-fee) /
            (entry*(1+spread/2)*(1+slip)*(1+fee))) - 1


def sample(rows, rule, spread=ASSUMED_SPREAD, slip=ASSUMED_SLIP, fee=FEE):
    closes = [r[4] for r in rows]
    # Signal sees closed bars only; earliest proxy entry is next candle open.
    return [net_ratio(rows[i+1][1], rows[i+1][4], spread, slip, fee)
            for i in range(20, len(rows)-1) if signal(rule, closes[:i+1])]


def wilson_lower(wins, n):
    if not n: return 0.
    z = 1.96; p = wins/n
    return (p+z*z/(2*n)-z*math.sqrt(p*(1-p)/n+z*z/(4*n*n)))/(1+z*z/n)


def stats(values, forecast=None):
    n=len(values); wins=sum(x>0 for x in values)
    avg=statistics.mean(values) if n else None
    se=statistics.stdev(values)/math.sqrt(n) if n>1 else None
    return {"n":n,"wins":wins,"win_rate":wins/n if n else None,
            "mean_net":avg,"nominal_mean_lower":avg-1.96*se if se is not None else None,
            "nominal_win_lower":wilson_lower(wins,n),
            "brier":statistics.mean((forecast-int(x>0))**2 for x in values)
                if n and forecast is not None else None}


def qualifies(a,b):
    # Deliberately strict screening, not proof: serial dependence/multiple testing.
    return all(s["n"]>=MIN_SAMPLE and s["nominal_mean_lower"] is not None
               and s["nominal_mean_lower"]>0 and s["nominal_win_lower"]>.5 for s in (a,b)) and b["brier"]<.25


def validate_rows(rows):
    out=[]
    for r in rows:
        t=r[0]; o,h,l,c=map(float,r[1:5])
        if type(t) is not int or t%3600 or not all(finite(v) and v>0 for v in (o,h,l,c)) or l>min(o,c) or h<max(o,c):
            raise ValueError("invalid closed candle")
        if out and t-out[-1][0]!=3600: raise ValueError("missing or duplicate candle")
        out.append((t,o,h,l,c))
    return out


def parse_archive(path, verify=True):
    blob=Path(path).read_bytes()
    if verify and hashlib.sha1(b"blob "+str(len(blob)).encode()+b"\0"+blob).hexdigest()!=ARCHIVE_BLOB:
        raise ValueError("Academy archive differs from frozen source")
    raw=json.loads(gzip.decompress(blob))
    result={}
    for pair in PAIRS:
        if raw[pair]["error"]: raise ValueError("provider error")
        rows=next(v for k,v in raw[pair]["result"].items() if k!="last")
        # Kraken final row is incomplete; the fixed Academy archive has 720 closed rows.
        result[pair]=validate_rows(rows[:-1])
        if len(result[pair])!=720: raise ValueError("unexpected archive length")
    return result


def compare(rows):
    if len(rows)<720: raise ValueError("need >=720 contiguous closed hours")
    rows=validate_rows(rows[-720:])
    blocks=[rows[:240],rows[240:480],rows[480:]]
    result={}
    for rule in RULES:
        values=[sample(block,rule) for block in blocks]
        p=(sum(x>0 for x in values[0])+1)/(len(values[0])+2)
        a,b,c=(stats(values[0]),stats(values[1],p),stats(values[2],p))
        ready=qualifies(a,b)
        result[rule]={"training":a,"validation":b,"test":c,"frozen_probability_net_positive":p,
                      "passed_screen":ready,"test_passed_screen":ready and qualifies(a,c),
                      "automatic_promotion":False}
    return result


def guardian(initial, equity, gross_losses_today, gross_losses_total, sigma, max_allocation=.02):
    numbers=(initial,equity,gross_losses_today,gross_losses_total,sigma,max_allocation)
    if not all(finite(x) for x in numbers) or initial<=0 or equity<0 or min(gross_losses_today,gross_losses_total,sigma)<0 or not 0<max_allocation<=.1:
        raise ValueError("invalid risk inputs")
    d=lambda x:D(str(x))
    # Gross losses do not net against wins; cap full all-inclusive spot notional.
    left=min(d(initial)*D(".01")-d(gross_losses_today),
             d(initial)*D(".05")-d(gross_losses_total))
    if left<=0: return 0.
    vol_scale=min(1.,.005/max(sigma,1e-12))
    size=min(d(equity)*d(max_allocation)*d(vol_scale),left,d(equity))
    return float(size.quantize(D(".01"),rounding=ROUND_DOWN))


def freshness(now, quote, previous=None):
    if not isinstance(quote,dict): return "missing_quote"
    t=quote.get("data_at"); c=quote.get("candle_at")
    b=quote.get("bid"); a=quote.get("ask")
    if type(now) is not int or type(t) is not int or type(c) is not int or not c<=t<=now:
        return "invalid_timestamps"
    if c%3600 or now-c>MAX_CANDLE_AGE or now-t>MAX_QUOTE_AGE:
        return "stale_quote_or_candle"
    if not all(finite(x) for x in (a,b)) or not 0<b<=a: return "invalid_bid_ask"
    if previous is not None and (t<=previous or t-previous>MAX_GAP):
        return "duplicate_or_collection_gap"
    return "ok"


def skepticism(spread, sample_evidence):
    if not finite(spread) or not 0<=spread<=.003: return "spread_invalid_or_too_wide"
    if not sample_evidence.get("passed_screen") or not sample_evidence.get("test_passed_screen"):
        return "insufficient_validated_historical_evidence"
    # Historical model assumes a full 0.1% spread; do not extend it to higher live cost.
    if spread>ASSUMED_SPREAD: return "spread_exceeds_test_assumption"
    return "research_candidate_only"


def review_quote(pair, candles, quote, now, previous, evidence, account):
    """Pure paper-shadow assessment. No order/ticket; no account writes."""
    result = {"pair":pair,"timestamp":now,"mode":"paper_shadow_only",
              "real_orders":False,"paper_orders":False,"automatic_promotion":False}
    status=freshness(now,quote,previous)
    if status!="ok":
        return dict(result,decision="abstain",reason=status)
    if pair not in PAIRS: raise ValueError("unapproved pair")
    rows=validate_rows(candles)
    if len(rows)<100 or rows[-1][0]+3600!=quote["candle_at"]:
        return dict(result,decision="abstain",reason="missing_or_unaligned_closed_candles")
    closes=[r[4] for r in rows]
    sigma=ewma(closes[-100:])
    spread=(quote["ask"]-quote["bid"])/quote["ask"]
    tests={}
    for rule in RULES:
        e=evidence.get(rule,{})
        tests[rule]={"signal":signal(rule,closes),
                     "historical_probability_net_positive":e.get("frozen_probability_net_positive"),
                     "screen":skepticism(spread,e)}
    size=guardian(account["initial"],account["equity"],account["gross_losses_today"],
                  account["gross_losses_total"],sigma)
    ready=[key for key,check in tests.items() if check["signal"] and check["screen"]=="research_candidate_only"]
    result.update(volatility_hourly=sigma,spread=spread,strategies=tests,
                  hypothetical_budget_eur=size,eligible_research_candidates=ready)
    # Even when historical evidence passes, prospective review remains locked; no entry.
    return dict(result,decision="abstain",
                reason="no_qualified_signal" if not ready else
                       ("risk_budget_exhausted" if size<=0 else "prospective_qualification_required"))


def collect_public_snapshot(pair):
    """Explicit, optional read-only collection; no private endpoint or secrets."""
    import time
    import urllib.request
    from historical_lab import candles
    from collection import closed_candles
    raw=candles(pair)
    closed_at,_=closed_candles(raw,int(time.time()),100)
    url="https://api.kraken.com/0/public/Ticker?pair="+pair
    with urllib.request.urlopen(url,timeout=25) as f:
        d=json.load(f)
    if d.get("error"): raise ValueError("provider ticker error")
    q=next(iter(d["result"].values()))
    now=int(time.time())
    return raw,{"bid":float(q["b"][0]),"ask":float(q["a"][0]),
                "data_at":now,"candle_at":closed_at},now


def audit(report):
    if report.get("mode")!="paper_only" or report.get("treasury",{}).get("real_money") is not False:
        raise ValueError("not a paper ledger")
    history=report.get("shadow_skeptic_history",[])
    times=[x["timestamp"] for x in history]
    if any(b<=a for a,b in zip(times,times[1:])): raise ValueError("unordered history")
    gaps=[b-a for a,b in zip(times,times[1:])]
    audits=Counter(x["difference"] if "difference" in x else
                   ("approved" if x["decision"]=="approved" else
                    next((s["role"] for s in x["stages"] if not s["passed"]),"unknown"))
                   for x in report.get("desk_audit",[]))
    reasons=Counter(e.get("reason","unknown") for s in history for e in s.get("entries",{}).values())
    return {"shadow_receipts":len(history),"max_gap_seconds":max(gaps,default=0),
            "gaps_over_90min":sum(g>MAX_GAP for g in gaps),"desk_audits":dict(audits),
            "shadow_reasons":dict(reasons),"last":report.get("last"),"treasury":report.get("treasury"),
            "current_risk":report.get("risk"),
            "limitations":["Bounded audit history, not every past collection.",
                           "Gap detection is not scheduler repair; no old quotes are replayed."]}


def historical_report(path):
    data=parse_archive(path)
    return {"mode":"retrospective_research_only","academy_commit":ACADEMY_COMMIT,
            "archive_blob":ARCHIVE_BLOB,"real_orders":False,"paper_orders":False,
            "automatic_promotion":False,"parameters":{"fee_per_side":FEE,"spread_assumed":ASSUMED_SPREAD,
            "slip_per_side":ASSUMED_SLIP,"minimum_sample":MIN_SAMPLE,"block_hours":240},
            "assets":{p:{"candles":len(rows),"first_open_utc":datetime.fromtimestamp(rows[0][0],timezone.utc).isoformat(),
                         "last_close_utc":datetime.fromtimestamp(rows[-1][0]+3600,timezone.utc).isoformat(),
                         "rules":compare(rows),
                         "test_cost_sensitivity":{r:{
                            "gross_before_costs":stats(sample(rows[480:],r,0.,0.,0.)),
                            "low_spread_fee_only_proxy":stats(sample(rows[480:],r,.0001,0.,FEE))}
                            for r in RULES}} for p,rows in data.items()},
            "limitations":["Previously revealed Academy archive; chronological blocks are not independent future evidence.",
                           "Next-open and next-close execution proxies, no actual historical bid/ask or fill.",
                           "Sensitivity uses 0.01% round-trip spread with no extra slippage; still not actual fills.",
                           "Conditional one-hour net returns; not a common multi-asset portfolio.",
                           "Nominal statistical intervals ignore dependence and multiple testing.",
                           "No promotion or orders, even if a rule passes. New locked prospective evidence required."]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path); p.add_argument("--audit",type=Path)
    p.add_argument("--capture",action="store_true",help="explicit public quote capture, no writes")
    p.add_argument("--previous",type=int,help="previous collection timestamp for gap detection")
    p.add_argument("--audit-source-commit",help="caller-supplied source commit identifier")
    args=p.parse_args()
    if not args.archive and not args.audit: p.error("provide --archive and/or --audit")
    result={}
    if args.archive: result["historical"]=historical_report(args.archive)
    if args.audit:
        result["forward_diagnostic"]=audit(json.loads(args.audit.read_text()))
        if args.audit_source_commit:
            if len(args.audit_source_commit)!=40 or any(c not in "0123456789abcdef" for c in args.audit_source_commit):
                p.error("invalid commit identifier")
            result["forward_diagnostic"]["source_commit"]=args.audit_source_commit
    if args.capture:
        if not args.archive: p.error("--capture needs the frozen --archive")
        if args.previous is None: p.error("--capture needs --previous (last collection timestamp; 0 for first)")
        import time
        reviews={}
        for pair in PAIRS:
            try:
                rows,q,now=collect_public_snapshot(pair)
                reviews[pair]=review_quote(pair,rows,q,now,args.previous or None,
                    result["historical"]["assets"][pair]["rules"],
                    {"initial":20.,"equity":20.,"gross_losses_today":0.,"gross_losses_total":0.})
            except Exception as exc:
                reviews[pair]={"decision":"abstain","reason":"collection_or_validation_failure",
                               "error":type(exc).__name__,"timestamp":int(time.time())}
        result["public_snapshot"]={"mode":"paper_shadow_only","orders":False,"reviews":reviews,
            "note":"Illustrative fresh 20 EUR research budget only; no simulated account or order."}
    print(json.dumps(result,indent=2,allow_nan=False))

if __name__=="__main__": main()
