"""Read-only discovery of candidate wallet activity; never qualifies a leader."""
import json,time,urllib.request,os
from pathlib import Path
from decimal import Decimal
RPC="https://api.mainnet-beta.solana.com"
USDC="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
RPC_FALLBACK="https://solana-rpc.publicnode.com"
def rpc(method,params):
    failures=[]
    for endpoint in (RPC,RPC_FALLBACK):
        try:
            req=urllib.request.Request(endpoint,data=json.dumps({"jsonrpc":"2.0","id":1,"method":method,"params":params}).encode(),headers={"Content-Type":"application/json","User-Agent":"GegeResearch/1"})
            with urllib.request.urlopen(req,timeout=8) as response:d=json.load(response)
            if "error" in d:
                raise RuntimeError("RPC code "+str(d["error"].get("code","unknown")))
            if "result" not in d:raise RuntimeError("Missing RPC result")
            return d["result"]
        except (OSError,ValueError,RuntimeError,TypeError) as e:
            if isinstance(e,RuntimeError) and str(e)=="RPC code -32015":
                raise
            failures.append(endpoint+": "+type(e).__name__+" "+str(getattr(e,"code",str(e) if isinstance(e,RuntimeError) else "")))
    raise RuntimeError("; ".join(failures))
def balances(rows):
    out={}
    for b in rows:
        if not b.get("owner"):continue
        k=(b["owner"],b["mint"]);v=b["uiTokenAmount"]
        out[k]=out.get(k,Decimal(0))+Decimal(v["amount"])/(Decimal(10)**v["decimals"])
    return out
def candidates(tx,mint,signature,observed):
    if not tx or not tx.get("blockTime") or not tx.get("meta") or tx["meta"].get("err") is not None:return []
    m=tx["meta"];a=balances(m.get("preTokenBalances",[]));b=balances(m.get("postTokenBalances",[]))
    signers={k["pubkey"] for k in tx["transaction"]["message"]["accountKeys"] if isinstance(k,dict) and k.get("signer")}
    result=[]
    for wallet in signers:
        delta=b.get((wallet,mint),0)-a.get((wallet,mint),0)
        spend=a.get((wallet,USDC),0)-b.get((wallet,USDC),0)
        if delta>0 and spend>=100:
            result.append({"id":signature+":"+wallet+":"+mint,"wallet":wallet,"contract":mint,"time":tx["blockTime"],"observed_at":observed,"usdc_net_out":str(spend),"token_net_in":str(delta),"leader_verified":False,"classification":"candidate_balance_change_not_verified_swap"})
    return result
def main():
    p=Path("docs/copy_radar.json");d=json.loads(p.read_text()) if p.exists() else {"observations":{},"seen":[]}
    now=int(time.time());errors=[];calls=0
    source=Path("docs/early_bird.json")
    tokens=json.loads(source.read_text()).get("tokens",{}) if source.exists() else {}
    pairs=sorted(((a,t) for a,t in tokens.items() if t.get("pair") and 0<=now-t.get("detected",0)<=86400),key=lambda x:x[1]["detected"],reverse=True)
    seen=set(d["seen"]);checked=0;unsupported=0;decoded=0
    for mint,t in pairs[:4]:
        try:
            sigs=rpc("getSignaturesForAddress",[t["pair"],{"limit":5,"commitment":"finalized"}]);calls+=1;checked+=1
            for s in sigs:
                sig=s["signature"];key=sig+":"+mint
                if key in seen or s.get("err") is not None:continue
                try:
                    tx=rpc("getTransaction",[sig,{"encoding":"jsonParsed","maxSupportedTransactionVersion":0,"commitment":"finalized"}]);calls+=1
                except RuntimeError as exc:
                    if str(exc)!="RPC code -32015":raise
                    calls+=1
                    unsupported+=1
                    continue
                if tx is None:continue
                decoded+=1
                for item in candidates(tx,mint,sig,int(time.time())):d["observations"][item["id"]]=item
                seen.add(key)
                time.sleep(.4)
        except Exception as e:
            errors.append({"type":type(e).__name__,"http_status":getattr(e,"code",None),"detail":str(e)[:400] if isinstance(e,RuntimeError) else type(e).__name__});break
    d["seen"]=sorted(seen)[-5000:]
    d["observations"]=dict(sorted(d["observations"].items(),key=lambda x:x[1]["observed_at"])[-2000:])
    d.update(updated=now,unsupported_transactions=unsupported,decoded_transactions=decoded,checked_pools=checked,rpc_calls=calls,errors=errors,status="provider_error" if errors else "observing" if checked else "no_recent_pools",mode="discovery_only",limitations=["USDC net balance changes are not verified swaps or profits","No verified leaderboard or executable quotes","Polling misses transactions; no second-level timing","No signals authorized for Copy Hunter"])
    tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(d,indent=2));os.replace(tmp,p)
if __name__=="__main__":main()
