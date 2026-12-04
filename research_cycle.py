"""Independent research stages; no real orders."""
import json,subprocess,sys,time,os
from pathlib import Path
def main():
    stages=[]
    for name in ("swarm","copy_hunter","quantum_gauss","concorde","prospective_genes"):
        start=int(time.time())
        try:
            r=subprocess.run([sys.executable,name+".py"],timeout=120,capture_output=True,text=True)
            stages.append({"stage":name,"started":start,"ended":int(time.time()),"status":"exit_ok" if r.returncode==0 else "failed","returncode":r.returncode})
        except (OSError,subprocess.TimeoutExpired) as e:
            stages.append({"stage":name,"started":start,"ended":int(time.time()),"status":"failed","error":type(e).__name__})
    p=Path("docs/research_cycle.json");tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"mode":"paper_research_only","updated":int(time.time()),"stages":stages},indent=2));os.replace(tmp,p)
if __name__=="__main__":main()
