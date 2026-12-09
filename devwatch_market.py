"""Partial DevWatch evidence from consecutive public market observations."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from devwatch import LIQUIDITY_DROP

MAX_GAP_SECONDS = 3600

def timestamp(report):
    return datetime.fromisoformat(report["timestamp"].replace("Z", "+00:00")).timestamp()

def liquidity(row):
    value = Decimal(str(row["liquidity_usd"]))
    if not value.is_finite() or value < 0:
        raise ValueError("Invalid liquidity")
    return value

def annotate(report, previous):
    prior = {(r.get("address"), r.get("pool_address")): r
             for r in previous.get("observations", []) if isinstance(r, dict)}
    for row in report.get("observations", []):
        result = {"status": "unverified", "alerts": [],
                  "wallet_status": "unverified", "mode": "research_only",
                  "paper_exit_suggested": False}
        row["devwatch"] = result
        try:
            key = (row.get("address"), row.get("pool_address"))
            if not all(isinstance(k, str) and k for k in key):
                raise ValueError("Missing token or pool identity")
            gap = timestamp(report) - timestamp(previous)
            if not 0 < gap <= MAX_GAP_SECONDS:
                raise ValueError("Previous observation too old or unordered")
            old = liquidity(prior[key])
            new = liquidity(row)
            if old <= 0:
                raise ValueError("Missing positive baseline")
            drop = (old - new) / old
            result.update(status="partial", liquidity_status="observed",
                          comparison_seconds=gap, source="DexScreener",
                          reason="Wallet ownership unverified; USD liquidity may change with prices")
            if drop >= LIQUIDITY_DROP:
                result["alerts"].append({"type": "pool_liquidity_drop",
                    "decline_pct": float(round(drop * 100, 2)),
                    "meaning": "Reported USD liquidity decline, not proof of withdrawal"})
        except (KeyError, ValueError, TypeError, InvalidOperation, AttributeError, OverflowError):
            result["reason"] = "No comparable recent same-pool liquidity evidence"
    return report
