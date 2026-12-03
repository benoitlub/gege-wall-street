"""Paper-only copy research. Inputs must be independently verified, timestamped.
No wallet, orders, or invented leaderboard. USD signal thresholds; EUR paper cash.
"""
import json,math,os,time
from pathlib import Path
from decimal import Decimal
from guardian import token_gate,budget,daily_block

DELAYS=(15,30,45,60)
def number(x):
    return type(x) in (int,float) and math.isfinite(x)
def gate(s,q):
    if not (s.get("leader_verified") is True and number(s.get("leader_asof")) and s["leader_asof"]<s["time"] and number(s.get("buy_usd")) and s["buy_usd"]>=100):return "leader_signal_unverified"
    if not token_gate(q):return "guardian_rejected"
    if not (q.get("holders_verified") is True and number(q.get("holders")) and q["holders"]>=100 and q.get("insiders_verified") is True and number(q.get("insider_pct")) and 0<=q["insider_pct"]<=10):return "ownership_rejected"
    if not (number(q.get("tax_pct")) and 0<=q["tax_pct"]<=3 and q.get("unique_contract_verified") is True):return "tax_or_copy_rejected"
    if not (number(q.get("liquidity_usd")) and q["liquidity_usd"]>=25000 and number(q.get("market_cap_usd")) and q["market_cap_usd"]>0):return "liquidity_rejected"
    if not (q.get("executable_quote_verified") is True and all(number(q.get(k)) and q[k]>0 for k in ("ask_eur","bid_eur","usd_per_eur")) and q["bid_eur"]<=q["ask_eur"]):return "quote_unverified"
    return None

def replay(signals,quotes,delay):
    cash=Decimal("20");events=[];available=0;seen=set()
    for s in sorted(signals,key=lambda s:s["time"]):
        key=s["id"]
        if key in seen:continue
        seen.add(key)
        t=s["time"]+delay
        if t<available or daily_block(events,t):continue
        rows=sorted((q for q in quotes if q.get("contract")==s["contract"] and q["time"]>=t),key=lambda q:q["time"])
        q=next(iter(rows),None)
        reason="missing_timely_quote" if q is None or q["time"]>t+5 else gate(s,q)
        if reason:
            events.append({"action":"skip","id":key,"timestamp":t,"reason":reason});continue
        size=min(budget(cash),Decimal(str(q["market_cap_usd"]*.03/q["usd_per_eur"])))
        if size<=0:continue
        entry=q["ask_eur"]*(1+.003+q["tax_pct"]/100)
        events.append({"action":"open","id":key,"timestamp":q["time"],"budget":str(size)})
        deadline=q["time"]+1500;peak=entry;exitq=None;why=None
        for x in rows[1:]:
            if x["time"]<=q["time"]:continue
            if x.get("executable_quote_verified") is not True or not number(x.get("bid_eur")) or x["bid_eur"]<=0 or not number(x.get("tax_pct")) or not 0<=x["tax_pct"]<=100:continue
            price=x["bid_eur"]*(1-.003-x["tax_pct"]/100)
            peak=max(peak,price)
            if price<=entry*.8:why="observed_stop"
            elif peak>=entry*1.2 and price<=peak*.95:why="spike_trailing_exit"
            elif x["time"]>=deadline:why="time_exit"
            if why:exitq=x;break
        if exitq is None:
            events.append({"action":"unresolved","id":key,"timestamp":q["time"],"reason":"no_verified_exit"});return {"cash_eur":str(cash-size),"unresolved_budget_eur":str(size),"events":events,"status":"unresolved"}
        proceeds=max(0,exitq["bid_eur"]*(1-.003-exitq["tax_pct"]/100))
        net=size*Decimal(str(proceeds/entry-1));cash+=net;available=exitq["time"]
        events.append({"action":"close","id":key,"timestamp":available,"net":str(net),"reason":why,"late_exit":available>deadline})
    return {"cash_eur":str(cash),"events":events,"status":"replayed"}

def main():
    p=Path("research/copy_feed.json")
    d=json.loads(p.read_text()) if p.exists() else {}
    signals=d.get("signals",[]);quotes=d.get("quotes",[])
    report={"mode":"paper_replay_only","updated":int(time.time()),"status":"replay_available" if signals and quotes else "blocked_missing_verified_feed","signals":len(signals),"quotes":len(quotes),"experiments":{str(n):replay(signals,quotes,n) for n in DELAYS},"limitations":["No connected leaderboard or live wallet feed","Verification flags require trusted upstream evidence; not self-verifying","25-minute target and observed stop cannot guarantee exit","Independent experiments; no real orders"]}
    out=Path("docs/copy_hunter.json");tmp=out.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2));os.replace(tmp,out)
if __name__=="__main__":main()
