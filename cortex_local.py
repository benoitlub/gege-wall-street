"""Offline Cortex research queue; no network, orders, or portfolio changes."""
import json
import math
from pathlib import Path
from datetime import datetime, timezone

def propose(report):
    assets = report.get("assets", {})
    rows = []
    for pair, asset in sorted(assets.items()):
        if not isinstance(asset, dict) or "error" in asset:
            continue
        spot = asset.get("spot", {})
        cash = spot.get("cash", {}).get("net_return")
        hold = spot.get("buy_hold", {}).get("net_return")
        if not all(type(v) in (float, int) and math.isfinite(v) for v in (cash, hold)):
            continue
        for family in ("momentum", "reversal", "breakout"):
            m = spot.get(family, {})
            gain, dd, n = (m.get(k) for k in ("net_return", "max_drawdown", "executions"))
            if not all(type(v) in (float, int) and math.isfinite(v) for v in (gain, dd, n)):
                continue
            rows.append({"pair": pair, "family": family, "net_return": gain,
                         "drawdown": dd, "executions": n, "cash_return": cash,
                         "buy_hold_return": hold, "last_candle": asset.get("last")})
    # Prioritize investigating a failed or weak rule, not promoting a historical winner.
    rows.sort(key=lambda r: (r["net_return"] - max(r["cash_return"], r["buy_hold_return"]), r["pair"], r["family"]))
    hypotheses = []
    if rows:
        r = rows[0]
        hypotheses.append({"family": r["family"], "pair": r["pair"],
            "hypothesis": "Tester si un filtre de volatilite reduit les pertes nettes de cette regle.",
            "required_data": "Nouvelles bougies horaires apres la fenetre observee, frais et spread.",
            "falsification": "Rejeter si le rendement net ne depasse pas la regle originale et cash, ou si le drawdown augmente.",
            "validated": False, "implemented": False, "historical_context": r})
    return {"source": "local_rules_not_ai", "mode": "research_only",
            "status": "proposed" if hypotheses else "insufficient_data",
            "source_timestamp": report.get("timestamp"), "hypotheses": hypotheses,
            "observed_comparisons": len(rows),
            "limitations": ["Hypothese issue d'une regle fixe, pas d'une IA.",
                            "Aucun nouveau backtest execute; aucune promotion automatique."]}

def main():
    report = json.loads(Path("docs/backtest.json").read_text())
    result = propose(report)
    result["generated_at"] = datetime.now(timezone.utc).isoformat()
    path = Path("docs/cortex_local.json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)

if __name__ == "__main__":
    main()
