"""Contracts shared by the two prospective paper collectors."""
import json
import math
import os

PAIRS = ("XBTEUR", "ETHEUR", "SOLEUR")
CANDLE_SECONDS = 3600
MAX_CANDLE_AGE = 10800


def closed_candles(rows, now, minimum):
    if len(rows) < minimum:
        raise ValueError("Insufficient candles")
    starts = [int(row[0]) for row in rows]
    if any(b - a != CANDLE_SECONDS for a, b in zip(starts, starts[1:])):
        raise ValueError("Duplicate or non-contiguous candles")
    closed_at = starts[-1] + CANDLE_SECONDS
    if closed_at > now:
        raise ValueError("Future candle")
    if now - closed_at > MAX_CANDLE_AGE:
        raise ValueError("Stale candles")
    prices = [float(row[4]) for row in rows]
    if any(not math.isfinite(price) or price <= 0 for price in prices):
        raise ValueError("Invalid candle price")
    return closed_at, prices


def record(state, report_key, attempted_at, observations, diagnostics):
    previous = state.get("collection", {})
    last_valid = previous.get("last_valid", {}) | observations
    assets = {}
    for pair in PAIRS:
        last = last_valid.get(pair)
        assets[pair] = {
            **diagnostics[pair],
            "last_success_at": last["collected_at"] if last else None,
            "data_at": last["data_at"] if last else None,
            "age_seconds": attempted_at - last["data_at"] if last else None,
        }
    statuses = {asset["status"] for asset in assets.values()}
    success = statuses != {"error"}
    if observations:
        state[report_key] = max(q["collected_at"] for q in observations.values())
    state["collection"] = {
        "version": 1,
        "attempted_at": attempted_at,
        "last_success_at": state.get(report_key) if observations else previous.get("last_success_at"),
        "status": ("partial" if success else "failed") if "error" in statuses
        else ("ok" if observations else "unchanged"),
        "assets": assets,
        "last_valid": last_valid,
    }
    return success


def save(path, state):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, allow_nan=False) + "\n")
    os.replace(tmp, path)
