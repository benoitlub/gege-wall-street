"""Paper-only comparison of sizing on recorded Forward decisions. No network or orders."""
import argparse, hashlib, json, unittest
from datetime import datetime, timezone
from decimal import Decimal as D, ROUND_DOWN
from pathlib import Path

PROFILES = (("Original",D("20"),D(".02")),("XL",D("100"),D(".02")),("Flex",D("100"),D(".10")))
FEE = D(".003")
BASE_COMMIT = "9c3ff25ca1e00ab2c494b6537d4ea648cb84415a"
BASE_COUNT = 285
BASE_HASH = "91391b55e44a62bf7bf6cd7d82c8ddc875bbef9c287803847c9ba3118caabaee"
HIST_START = 1798153200
START = 1798455600  # 2026-12-28 11:00 UTC
END = START + 7*86400

def iso(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).isoformat()

def digest(events):
    return hashlib.sha256(json.dumps(events,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def validate(report):
    if report.get("mode") != "paper_only" or report.get("treasury",{}).get("real_money") is not False:
        raise ValueError("Not a paper-only ledger")
    events=report["events"]
    if len(events)<BASE_COUNT or digest(events[:BASE_COUNT])!=BASE_HASH:
        raise ValueError("Frozen source history differs; do not reset")
    last=0
    pos=None
    for e in events:
        t=e["timestamp"]; action=e["action"]
        if type(t) is not int or t<=last or action not in ("open","close","cash"):
            raise ValueError("Invalid chronology or action")
        last=t
        if action in ("open","close"):
            price=D(str(e["price"]))
            if not price.is_finite() or price<=0 or e["pair"] not in ("XBTEUR","ETHEUR","SOLEUR"):
                raise ValueError("Invalid price or pair")
        if action=="open":
            if pos is not None or e.get("signal")!=1: raise ValueError("Invalid entry")
            pos=e["pair"]
        elif action=="close":
            if pos!=e["pair"]: raise ValueError("Unmatched exit")
            pos=None
        elif pos is not None:
            raise ValueError("Cash event while invested")
    return events

def replay(events,start,end=None):
    results={}
    for name,initial,rate in PROFILES:
        equity=peak=initial; dd=D(0); pos=None; trades=[]; losses={}
        for e in events:
            t=e["timestamp"]
            if t<start or (end is not None and t>=end): continue
            action=e["action"]
            if action=="open":
                size=(equity*rate).quantize(D(".01"),rounding=ROUND_DOWN)
                pos=(e["pair"],D(str(e["price"])),size,t)
            elif action=="close" and pos is not None:
                pair,entry,size,opened=pos
                if pair!=e["pair"]: raise ValueError("Mismatched pair")
                pnl=(size*(D(str(e["price"]))/entry*(1-FEE)/(1+FEE)-1)).quantize(D(".00000001"))
                equity+=pnl; peak=max(peak,equity)
                dd=max(dd,(peak-equity)/peak)
                day=iso(t)[:10]
                if pnl<0: losses[day]=losses.get(day,D(0))-pnl
                trades.append({"pair":pair,"opened":iso(opened),"closed":iso(t),"size_eur":str(size),"net_eur":str(pnl)})
                pos=None
        results[name]={"initial_eur":str(initial),"allocation_pct":str(rate*100),
            "realized_equity_eur":str(equity),"cash_benchmark_eur":str(initial),"net_eur":str(equity-initial),
            "return_pct":str((equity/initial-1)*100),"realized_drawdown_pct":str(dd*100),
            "closed_trades":len(trades),"winning_trades":sum(D(x["net_eur"])>0 for x in trades),
            "max_daily_gross_loss_eur":str(max(losses.values(),default=D(0))),
            "daily_loss_1pct_breach":any(x>=initial*D(".01") for x in losses.values()),
            "cumulative_gross_loss_5pct_breach":sum(losses.values())>=initial*D(".05"),
            "open_position_not_marked":pos is not None,"open_budget_eur":str(pos[2]) if pos else None,
            "trades":trades}
    return {"start_utc":iso(start),"end_exclusive_utc":iso(end) if end else None,
        "cash_observations":sum(e["action"]=="cash" and e["timestamp"]>=start and (end is None or e["timestamp"]<end) for e in events),
        "portfolios":results}

def run(report):
    events=validate(report)
    return {"mode":"paper_sizing_replay_only","base_commit":BASE_COMMIT,"source_event_count":len(events),
        "source_last_event_utc":iso(events[-1]["timestamp"]),"source_sha256":digest(events),
        "historical_diagnostic":replay(events[:BASE_COUNT],HIST_START),
        "prospective_locked":replay(events,START,END),
        "limitations":["Recorded Forward entries/exits only; no independent signals.",
            "Historical diagnostic is retrospective; not evidence of prospective profitability.",
            "Prospective window fixed; no backdating/reset. Pre-window entries excluded.",
            "Observed ask/bid and assumed 0.3% fee each side; no extra slippage or venue minimum.",
            "Reinvested realized P&L, no Treasury reserves or payouts.",
            "Risk caps are proportional diagnostic flags, not vetoes. No intraperiod marking.",
            "Open positions are unmarked; end-exclusive window excludes later exits.",
            "No network/orders or changes to Forward. Re-run manually on newer unmodified ledger."]}

class Tests(unittest.TestCase):
    def events(self,price=102):
        return [{"timestamp":10,"action":"open","pair":"SOLEUR","price":100,"signal":1},
                {"timestamp":20,"action":"close","pair":"SOLEUR","price":price}]
    def test_sizes(self):
        r=replay(self.events(),1)["portfolios"]
        self.assertEqual([D(r[n]["trades"][0]["size_eur"]) for n,_,_ in PROFILES],[D(".4"),D("2"),D("10")])
        self.assertAlmostEqual(float(r["Original"]["return_pct"]),float(r["XL"]["return_pct"]),places=6)
        self.assertGreater(D(r["Flex"]["return_pct"]),D(r["XL"]["return_pct"]))
    def test_fees(self):
        self.assertLess(D(replay(self.events(100),1)["portfolios"]["XL"]["net_eur"]),0)
    def test_no_carry(self):
        self.assertEqual(replay(self.events(),15)["portfolios"]["XL"]["closed_trades"],0)
    def test_open_unmarked(self):
        self.assertTrue(replay(self.events(),1,15)["portfolios"]["XL"]["open_position_not_marked"])
    def test_no_future(self):
        self.assertEqual(replay(self.events(),1,10)["portfolios"]["XL"]["closed_trades"],0)
    def test_frozen_prefix(self):
        with self.assertRaises(ValueError):
            validate({"mode":"paper_only","treasury":{"real_money":False},"events":self.events()})
    def test_no_real_mode(self):
        with self.assertRaises(ValueError):
            validate({"mode":"live","treasury":{"real_money":True},"events":[]})

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger",nargs="?"); p.add_argument("--test",action="store_true")
    args=p.parse_args()
    if args.test: unittest.main(argv=["capital_replay"])
    if not args.ledger: p.error("Supply local Forward JSON or --test")
    print(json.dumps(run(json.loads(Path(args.ledger).read_text())),indent=2))
