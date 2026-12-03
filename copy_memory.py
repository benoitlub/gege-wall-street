"""Read-only wallet research; incomplete histories never qualify leaders."""
import json,time,os
from pathlib import Path
from decimal import Decimal
from copy_radar import rpc,balances,USDC

def roundtrip(tx,wallet,mint):
    if not tx or not tx.get("blockTime") or not tx.get("meta") or tx["meta"].get("err") is not None:return None
    m=tx["meta"];a=balances(m.get("preTokenBalances",[]));b=balances(m.get("postTokenBalances",[]))
    signers={k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"] if isinstance(k,dict) and k.get("signer")}
    if wallet not in signers:return None
    token=b.get((wallet,mint),0)-a.get((wallet,mint),0)
    usd=b.get((wallet,USDC),0)-a.get((wallet,USDC),0)
    if token*usd>=0:return None
    return {"time":tx["blockTime"],"token":str(token),"usdc":str(usd)}

def summarize(events):
    lots=[];profits=[];unmatched=0
    for e in sorted(events,key=lambda e:e["time"]):
        qty=Decimal(e["token"]);usd=Decimal(e["usdc"])
        if qty>0:lots.append([qty,-usd]);continue
        remaining=-qty
        if remaining>sum((l[0] for l in lots),Decimal(0)):
            unmatched+=1;lots=[];continue
        cost=Decimal(0)
        while remaining>0:
            l=lots[0];take=min(remaining,l[0]);c=l[1]*take/l[0];cost+=c;l[0]-=take;l[1]-=c;remaining-=take
            if l[0]==0:lots.pop(0)
        profits.append(usd-cost)
    return {"matched_sales":len(profits),"wins":sum(p>0 for p in profits),"losses":sum(p<0 for p in profits),"observed_gross_usdc":str(sum(profits,Decimal(0))),"unmatched_sales":unmatched,"open_lots":len(lots),"leader_verified":False}

def main():
    p=Path("docs/copy_memory.json");d=json.loads(p.read_text()) if p.exists() else {"wallets":{}}
    radar=Path("docs/copy_radar.json");obs=json.loads(radar.read_text()).get("observations",{}) if radar.exists() else {}
    for o in obs.values():
        key=o["wallet"]+":"+o["contract"];d["wallets"].setdefault(key,{"wallet":o["wallet"],"contract":o["contract"],"events":{},"last_checked":0})
    errors=[]
    for w in sorted(d["wallets"].values(),key=lambda w:w["last_checked"])[:2]:
        try:
            sigs=rpc("getSignaturesForAddress",[w["wallet"],{"limit":8,"commitment":"finalized"}])
            for s in sigs:
                if s["signature"] in w["events"] or s.get("err") is not None:continue
                tx=rpc("getTransaction",[s["signature"],{"encoding":"jsonParsed","maxSupportedTransactionVersion":0,"commitment":"finalized"}])
                e=roundtrip(tx,w["wallet"],w["contract"])
                if e:w["events"][s["signature"]]=e
                time.sleep(.4)
            w["last_checked"]=int(time.time())
        except Exception as e:errors.append(type(e).__name__);break
    for w in d["wallets"].values():w["metrics"]=summarize(w["events"].values())
    d.update(updated=int(time.time()),errors=errors,qualified_leaders=0,mode="incomplete_observation_only",ranking=sorted(d["wallets"],key=lambda k:Decimal(d["wallets"][k]["metrics"]["observed_gross_usdc"]),reverse=True),limitations=["Partial USDC balance changes, not verified swaps","Missing transactions, transfers and network fees may invalidate apparent profits","No wallet qualifies automatically"])
    tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(d,indent=2));os.replace(tmp,p)
if __name__=="__main__":main()
