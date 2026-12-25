"""Probability research only: no orders, no prediction-market account."""
import math,json,time,os,urllib.request,sys
from pathlib import Path

def probability(spot,strike,u,d,p,n):
    if not all(math.isfinite(x) for x in (spot,strike,u,d,p)) or min(spot,strike,u,d)<=0 or not 0<=p<=1 or not 1<=n<=100:raise ValueError("Invalid tree")
    return min(1.,max(0.,sum(math.comb(n,k)*p**k*(1-p)**(n-k) for k in range(n+1) if math.log(spot/strike)+k*math.log(u)+(n-k)*math.log(d)>1e-12)))

def estimate(history):
    returns=[math.log(b/a) for a,b in zip(history,history[1:])]
    up=[r for r in returns if r>0];down=[r for r in returns if r<=0]
    p=(len(up)+1)/(len(returns)+2)
    u=math.exp(sum(up)/len(up)) if up else 1.000001
    d=math.exp(sum(down)/len(down)) if down else .999999
    return u,d,p

def evaluate(prices,window=120,horizon=5):
    if len(prices)<window+horizon+1 or any(not math.isfinite(x) or x<=0 for x in prices):raise ValueError("Invalid prices")
    predictions=[]
    for i in range(window,len(prices)-horizon,horizon):
        u,d,p=estimate(prices[i-window:i+1])
        q=probability(prices[i],prices[i],u,d,p,horizon)
        actual=int(prices[i+horizon]>prices[i])
        predictions.append({"index":i,"probability_up":q,"actual_up":actual})
    n=len(predictions)
    brier=sum((x["probability_up"]-x["actual_up"])**2 for x in predictions)/n
    bins=[]
    for j in range(10):
        group=[x for x in predictions if min(9,int(x["probability_up"]*10))==j]
        if group:bins.append({"bin":j,"count":len(group),"predicted":sum(x["probability_up"] for x in group)/len(group),"observed":sum(x["actual_up"] for x in group)/len(group)})
    return {"predictions":n,"brier":brier,"baseline_brier":.25,"beats_coinflip":brier<.25,"calibration":bins,"latest":predictions[-10:]}

def collect():
    req=urllib.request.Request("https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1",headers={"User-Agent":"GegeResearch/1"})
    with urllib.request.urlopen(req,timeout=25) as f:d=json.load(f)
    if d["error"]:raise ValueError("Kraken error")
    rows=next(v for k,v in d["result"].items() if k!="last")[:-1]
    if any(int(b[0])-int(a[0])!=60 for a,b in zip(rows,rows[1:])):raise ValueError("Missing candles")
    if not rows or time.time()-int(rows[-1][0])>300:raise ValueError("Stale candles")
    return rows

def main(prospective=False):
    report={"mode":"probability_research_only","updated":int(time.time()),"status":"error","limitations":["Kraken BTC/USD proxy, not actual market settlement reference","No contract quotes or fees; no profitability estimate","Rolling sample overlaps earlier runs","Independent identical steps are a simplifying assumption"]}
    try:
        rows=collect();prices=[float(r[4]) for r in rows]
        report.update(status="completed",candles=len(rows),first=int(rows[0][0]),last=int(rows[-1][0]),models={str(w):evaluate(prices,w) for w in (60,120,240)})
        if prospective:
            from prospective_learning import update_ledger
            report["prospective"]=update_ledger(rows,int(time.time()))
            report["prospective_status"]="completed"
    except Exception as e:
        report["error"]=type(e).__name__
        if prospective: report["prospective_status"]="error"
        if report["status"]!="completed": report["status"]="error"
    p=Path("docs/quantum_gauss.json");tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2));os.replace(tmp,p)
    return report["status"]=="completed" and (not prospective or report.get("prospective_status")=="completed")
if __name__=="__main__":raise SystemExit(0 if main("--prospective" in sys.argv) else 1)
