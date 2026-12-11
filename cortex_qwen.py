"""Generate research commentary only, using the shared Poulpe Fiction local brain."""
import json, sys, subprocess, os
from pathlib import Path
from datetime import datetime, timezone

def main():
    source=json.loads(Path("docs/cortex_local.json").read_text())
    rows=source.get("hypotheses",[])
    report={"mode":"research_only","source":"qwen3-4b","generated_at":datetime.now(timezone.utc).isoformat(),"source_timestamp":source.get("source_timestamp"),"status":"insufficient_data","hypotheses":[]}
    if rows:
        schema={"type":"object","properties":{k:{"type":"string"} for k in ("diagnosis","hypothesis","falsification")},"required":["diagnosis","hypothesis","falsification"],"additionalProperties":False}
        request={"instruction":"Analyse ces observations historiques en français. Propose une hypothèse testable sur des données futures, sans inventer de chiffres ni recommander de transaction. Données: "+json.dumps(rows[:1],ensure_ascii=False),"schema":schema}
        try:
            result=subprocess.run([sys.executable,os.environ["LOCAL_BRAIN_SCRIPT"],os.environ["LOCAL_BRAIN_MODEL"]],input=json.dumps(request),text=True,capture_output=True,timeout=180,check=True)
            data=json.loads(result.stdout)
            out=data["output"]
            if set(out)!=set(schema["required"]) or not all(isinstance(v,str) and 0<len(v.strip())<=3000 for v in out.values()) or data.get("finish_reason")=="length":
                raise ValueError("Invalid inference")
            report.update(status="proposed",hypotheses=[{"pair":rows[0]["pair"],"family":rows[0]["family"],**out,"validated":False,"implemented":False}],seconds=data.get("seconds"))
        except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError) as e:
            report.update(status="unavailable",error=type(e).__name__)
    path=Path("docs/cortex_qwen.json")
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    tmp.replace(path)
    return 1 if report["status"]=="unavailable" else 0

if __name__=="__main__":
    sys.exit(main())
