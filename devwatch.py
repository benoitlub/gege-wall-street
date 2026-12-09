"""Read-only on-chain change detector for paper research.

This module does not poll providers, infer swaps from transfers, sign, or sell.
Each sample must come from a separately verified owner-level indexer. A missing
or stale measurement is UNVERIFIED, not zero or a reason to trade.
"""
from decimal import Decimal, InvalidOperation

CREATOR_DROP = Decimal("0.20")
CREATOR_ARM_SHARE = Decimal("0.005")
HOLDERS_DROP = Decimal("0.25")
HOLDERS_GONE = 3
LIQUIDITY_DROP = Decimal("0.30")
MAX_SAMPLE_AGE_SECONDS = 120


class EvidenceError(ValueError):
    """The observation cannot support a reliable comparison."""


def _decimal(value, field, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise EvidenceError(f"{field}: missing or invalid number")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise EvidenceError(f"{field}: invalid number") from exc
    if not number.is_finite() or number < 0 or (positive and number == 0):
        raise EvidenceError(f"{field}: out of range")
    return number


def _sample(s, name):
    if not isinstance(s, dict):
        raise EvidenceError(f"{name}: missing observation")
    provenance = s.get("verified")
    if not isinstance(provenance, dict) or any(
        provenance.get(k) is not True
        for k in ("creator_ownership", "holder_ownership", "pool_liquidity")
    ):
        raise EvidenceError(f"{name}: unverified wallet ownership or pool")
    mint, creator = s.get("mint"), s.get("creator_wallet")
    if not isinstance(mint, str) or not mint or not isinstance(creator, str) or not creator:
        raise EvidenceError(f"{name}: token or creator identity missing")
    stamp = s.get("observed_at")
    if type(stamp) not in (int, float) or not (0 < stamp < float("inf")):
        raise EvidenceError(f"{name}: invalid timestamp")
    supply = _decimal(s.get("supply_raw"), f"{name}.supply_raw", positive=True)
    creator_balance = _decimal(s.get("creator_balance_raw"), f"{name}.creator_balance_raw")
    if creator_balance > supply:
        raise EvidenceError(f"{name}: creator balance exceeds supply")
    liquidity = _decimal(s.get("pool_liquidity_usd"), f"{name}.pool_liquidity_usd", positive=True)
    holders = s.get("top_holders_raw")
    if not isinstance(holders, dict) or not holders or len(holders) > 10:
        raise EvidenceError(f"{name}: invalid holder set")
    if not all(isinstance(k, str) and k for k in holders):
        raise EvidenceError(f"{name}: invalid holder identity")
    balances = {address: _decimal(balance, f"{name}.holder_balance") for address, balance in holders.items()}
    return {"mint": mint, "creator_wallet": creator, "observed_at": stamp,
            "supply": supply, "creator": creator_balance, "liquidity": liquidity,
            "holders": balances}


def compare(baseline, current, *, now=None):
    """Produce evidence-only warnings, never execution instructions.

    Holding changes MAY reflect transfers, burns or sales. Thresholds alone
    cannot confirm a swap, a rug pull, or an executable exit price.
    """
    try:
        first = _sample(baseline, "baseline")
        last = _sample(current, "current")
        if first["mint"] != last["mint"] or first["creator_wallet"] != last["creator_wallet"]:
            raise EvidenceError("token or creator identity changed")
        if first["supply"] != last["supply"]:
            raise EvidenceError("token supply changed; normalize with verified supply first")
        if set(first["holders"]) != set(last["holders"]):
            raise EvidenceError("current sample must include every baseline holder, including zero balances")
        if not first["observed_at"] < last["observed_at"]:
            raise EvidenceError("observations not strictly ordered")
        if now is not None:
            if type(now) not in (float, int) or not last["observed_at"] <= now <= last["observed_at"] + MAX_SAMPLE_AGE_SECONDS:
                raise EvidenceError("current observation stale or in the future")
    except EvidenceError as exc:
        return {"status": "unverified", "alerts": [], "reason": str(exc),
                "paper_exit_suggested": False}

    alerts = []
    def warn(kind, decrease):
        alerts.append({"type": kind, "decline_pct": float((decrease * 100).quantize(Decimal("0.01"))),
                       "meaning": "balance or liquidity movement, NOT a proven sale"})

    creator_share = first["creator"] / first["supply"]
    if creator_share >= CREATOR_ARM_SHARE and first["creator"] > 0:
        delta = (first["creator"] - last["creator"]) / first["creator"]
        if delta >= CREATOR_DROP:
            warn("creator_balance_drop", delta)
    initial = sum(first["holders"].values(), Decimal("0"))
    current_total = sum(last["holders"].values(), Decimal("0"))
    if initial > 0:
        delta = (initial - current_total) / initial
        if delta >= HOLDERS_DROP:
            warn("baseline_holders_balance_drop", delta)
    empty = sum(1 for addr, value in first["holders"].items()
                if value > 0 and last["holders"][addr] == 0)
    if empty >= HOLDERS_GONE:
        alerts.append({"type": "baseline_holders_emptied", "count": empty,
                       "meaning": "balance movement, NOT a proven sale"})
    liq_delta = (first["liquidity"] - last["liquidity"]) / first["liquidity"]
    if liq_delta >= LIQUIDITY_DROP:
        warn("pool_liquidity_drop", liq_delta)
    return {"status": "warning" if alerts else "clear", "alerts": alerts,
            "mint": first["mint"], "observed_at": last["observed_at"],
            "paper_exit_suggested": bool(alerts),
            "limitations": "Research alert only: transfers are not proven sells; no fill is simulated."}
