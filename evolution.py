"""Research only. Genetic selection never changes Guardian or live portfolio."""
import itertools,json,math,random,time,os
from pathlib import Path
from historical_lab import candles
from swarm import signal,advance,PAIRS

SPACE=list(itertools.product(("trend","reversal","breakout"),(5,10,15,20,30,40,60),(.0025,.005,.0075,.01,.015),("both","long","short"),("all","calm","volatile")))
def target(h,g):
    family,n,k,direction,regime=g
    vol=sum(abs(b/a-1) for a,b in zip(h[-21:-1],h[-20:]))/20
    if (regime=="calm" and vol>.01) or (regime=="volatile" and vol<=.01):return 0
    s=signal(h,(family,n,k))
    return 0 if (direction=="long" and s<0) or (direction=="short" and s>0) else s

def evaluate(prices,start,end,g):
    s={}
    for i in range(start,end):
        # Signal from previous closed candle, fill at next close proxy.
        advance(s,(i+1)*3600,prices[i],target(prices[:i],g) if i<end-1 else 0)
    return {"equity":s.get("equity",20),"drawdown":s.get("drawdown",0),"closed":s.get("closed",0),"wins":s.get("wins",0)}
def score(m):
    return m["equity"]-20-40*m["drawdown"] if m["closed"]>=10 else -100
def mutate(g,rng):
    i=rng.randrange(5); a=list(g);a[i]=rng.choice(tuple(dict.fromkeys(x[i] for x in SPACE)));return tuple(a)
def evolve(prices,seed=42,rejected=()):
    if len(prices)<400 or any(not math.isfinite(p) or p<=0 for p in prices):raise ValueError("Invalid history")
    a,b=int(len(prices)*.6),int(len(prices)*.8)
    rng=random.Random(seed);allowed=[g for g in SPACE if g not in rejected];population=rng.sample(allowed,min(64,len(allowed)));seen={};generations=[]
    if not population:return {"tested":0,"candidate":False,"decision":"cash","reason":"all_genomes_archived"}
    for generation in range(12):
        for g in population:
            if g not in seen:seen[g]=evaluate(prices,65,a,g)
        elite=sorted(seen,key=lambda g:score(seen[g]),reverse=True)[:12]
        generations.append({"generation":generation+1,"unique":len(seen),"best_training_score":score(seen[elite[0]])})
        population=[g for g in dict.fromkeys(elite+[mutate(rng.choice(elite),rng) for _ in range(64)]+rng.sample(allowed,min(32,len(allowed)))) if g not in rejected]
    finalists=sorted(seen,key=lambda g:score(seen[g]),reverse=True)[:12]
    validation={g:evaluate(prices,a,b,g) for g in finalists}
    winner=max(finalists,key=lambda g:score(validation[g]))
    holdout=evaluate(prices,b,len(prices),winner)
    passed=score(validation[winner])>0 and score(holdout)>0 and holdout["drawdown"]<=.10
    return {"archived_exclusions":len(rejected),"tested":len(seen),"generations":generations,"genome":list(winner),"training":seen[winner],"validation":validation[winner],"holdout":holdout,"candidate":passed,"decision":"prospective_research_only" if passed else "cash","split":[a,b,len(prices)]}
def main():
    report={"mode":"research_only","updated":int(time.time()),"assets":{},"limitations":["Hourly close proxy; hypothetical shorts; fixed assumed costs","Rolling historical holdout may overlap prior runs; not independent across days","No automatic promotion or real orders"]}
    memory=Path("docs/prospective_genes.json")
    trials=json.loads(memory.read_text()).get("trials",{}) if memory.exists() else {}
    for pair in PAIRS:
        try:
            rejected={tuple(t["genome"]) for t in trials.values() if t.get("pair")==pair and t.get("status") in ("rejected_no_edge","rejected_drawdown")}
            rows=candles(pair);report["assets"][pair]=evolve([float(r[4]) for r in rows],rejected=rejected)
        except Exception as e:report["assets"][pair]={"error":type(e).__name__}
    p=Path("docs/evolution.json");tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2));os.replace(tmp,p)
if __name__=="__main__":main()
