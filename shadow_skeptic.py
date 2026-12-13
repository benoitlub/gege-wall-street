"""Passive paper diagnostics. No I/O, decision, ticket, or execution interface."""

from datetime import datetime, timezone
from decimal import Decimal
import math

from collection import CANDLE_SECONDS, MAX_CANDLE_AGE, PAIRS

# A receipt's quote may lag while the remaining market requests finish.
MAX_QUOTE_AGE = 180
STOP_STRESS = Decimal("0.25")
DESK_SPREAD_LIMIT = Decimal("0.003")
DESK_SCORE_MIN = 0.01


def utc(stamp):
    if type(stamp) is int and 0 < stamp < 253402300800:
        return datetime.fromtimestamp(stamp, timezone.utc).isoformat()
    return None


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def costs(bid, ask, fee, budget=None):
    bid, ask = Decimal(str(bid)), Decimal(str(ask))
    def net(exit_price):
        return exit_price / ask * (1 - fee) / (1 + fee) - 1
    immediate = net(bid)
    # This is a scenario, not an actual stop or an assumed fill guarantee.
    worse = min(bid, ask * (1 - STOP_STRESS))
    stressed = net(worse)
    row = {
        "assumed_fee_each_side_pct": str(fee * 100),
        "spread_pct_of_ask": round(float((ask - bid) / ask * 100), 6),
        "immediate_net_pct": round(float(immediate * 100), 6),
        "hypothetical_adverse_bid": str(worse),
        "hypothetical_adverse_net_pct": round(float(stressed * 100), 6),
        "hypothetical_target": None,
        "reward_to_risk": None,
    }
    if number(budget) and budget > 0:
        amount = Decimal(str(budget))
        row["paper_budget_eur"] = str(amount)
        row["immediate_net_eur"] = str((amount * immediate).quantize(Decimal("0.00000001")))
        row["hypothetical_adverse_net_eur"] = str((amount * stressed).quantize(Decimal("0.00000001")))
    return row


def inspect(*, stamp, observations, diagnostics, audit, was_open, fee):
    result = {
        "version": 1, "mode": "paper_shadow_only", "timestamp": stamp,
        "timestamp_utc": utc(stamp), "desk_decision": audit.get("decision") if audit else None,
        "entries": {},
    }
    audit = audit or {}
    ticket = audit.get("ticket", {})
    considered = audit.get("analysis", {}).get("pair")
    failed = next((stage["role"] for stage in audit.get("stages", []) if not stage["passed"]), None)
    all_quotes = all(diagnostics.get(p, {}).get("status") == "ok" and p in observations for p in PAIRS)

    for pair in PAIRS:
        q = observations.get(pair, {})
        candle = q.get("candle_at")
        quote = q.get("data_at")
        row = {"candle_closed_at": utc(candle), "quote_at": utc(quote)}
        result["entries"][pair] = row
        def verdict(decision, reason):
            row.update(verdict=decision, reason=reason)
        if diagnostics.get(pair, {}).get("status") != "ok" or not q:
            verdict("WAIT", "no_new_valid_observation")
            continue
        if not utc(candle) or not utc(quote) or candle % CANDLE_SECONDS or not candle <= quote <= stamp:
            verdict("WAIT", "invalid_or_unclosed_candle_time")
            continue
        if quote - candle > MAX_CANDLE_AGE or stamp - candle > MAX_CANDLE_AGE:
            verdict("WAIT", "stale_closed_candle")
            continue
        if stamp - quote > MAX_QUOTE_AGE:
            verdict("WAIT", "stale_quote")
            continue
        bid, ask, score = q.get("bid"), q.get("ask"), q.get("score")
        if not all(number(v) for v in (bid, ask, score)) or not 0 < bid <= ask:
            verdict("WAIT", "invalid_bid_ask_or_score")
            continue
        if type(q.get("signal")) is not int or q["signal"] not in (-1, 0, 1):
            verdict("WAIT", "missing_or_invalid_signal")
            continue
        row["economics"] = costs(bid, ask, fee, ticket.get("budget") if ticket.get("pair") == pair else None)
        if was_open:
            verdict("SKIP", "existing_position_not_an_entry")
        elif q["signal"] != 1:
            verdict("SKIP", "no_positive_paper_entry_signal")
        elif not all_quotes:
            verdict("WAIT", "comparison_incomplete")
        elif not audit:
            verdict("WAIT", "no_current_desk_decision")
        elif considered != pair:
            verdict("SKIP", "not_selected_by_existing_desk")
        elif score <= DESK_SCORE_MIN:
            verdict("SKIP", "trend_score_below_existing_desk_minimum")
        elif (ask - bid) / ask > float(DESK_SPREAD_LIMIT):
            verdict("SKIP", "spread_exceeds_existing_desk_limit")
        elif failed == "Guardian":
            verdict("SKIP", "existing_desk_guardian_block")
        elif audit.get("decision") == "approved" and ticket.get("pair") == pair:
            verdict("PASS", "observed_checks_pass_in_paper_only")
        else:
            verdict("SKIP", "existing_desk_did_not_approve")
    return result
