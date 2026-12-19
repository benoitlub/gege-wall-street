"""Feuch Roll Contre-Pied: paired prospective, long-only paper experiment."""
import math
from copy import deepcopy

HOUR = 3600
ALLOCATION = 0.10
FEE = 0.003
STARTING_EUR = 20.0
BRANCHES = ("cassure_directe", "contre_pied")


def portfolio():
    return {"equity": STARTING_EUR, "peak": STARTING_EUR, "drawdown": 0.0,
            "closed": 0, "wins": 0, "losses": 0, "position": None,
            "queued": None, "pending": None, "events": []}


def observe(ledger, stamp, prices):
    """Use only the last closed candle and its past. A decision cannot fill on its own candle."""
    if type(stamp) is not int or stamp <= 0 or len(prices) < 21:
        raise ValueError("Invalid closed-candle observation")
    window = prices[-21:]
    if any(not math.isfinite(p) or p <= 0 for p in window):
        raise ValueError("Invalid closed-candle prices")
    last = ledger.get("last", 0)
    if stamp <= last:
        return ledger
    ledger = deepcopy(ledger)
    price, level = window[-1], max(window[:-1])
    consecutive = last > 0 and stamp - last == HOUR
    lab = ledger.setdefault("portfolios", {name: portfolio() for name in BRANCHES})
    for name in BRANCHES:
        s = lab[name]
        event = None
        pos = s["position"]
        just_exited = False
        if pos and stamp - pos["stamp"] >= 2 * HOUR:
            pnl = pos["budget"] * ((price / pos["price"]) * (1-FEE) / (1+FEE) - 1)
            s["equity"] += pnl
            s["peak"] = max(s["peak"], s["equity"])
            s["drawdown"] = max(s["drawdown"], 1 - s["equity"] / s["peak"])
            s["closed"] += 1
            s["wins"] += int(pnl > 0)
            s["losses"] += int(pnl < 0)
            s["position"] = None
            event = {"action": "close", "net": pnl, "held_seconds": stamp - pos["stamp"],
                     "gap": not consecutive}
            just_exited = True
        if not consecutive:
            s["pending"], s["queued"] = None, None
        if not just_exited and not s["position"] and s["queued"]:
            order, s["queued"] = s["queued"], None
            # Fixed paper limits are identical in both branches.
            if stamp - order["signal_at"] == HOUR and s["equity"] >= 10 and s["drawdown"] < .10:
                s["position"] = {"stamp": stamp, "price": price, "budget": ALLOCATION * s["equity"]}
                event = {"action": "open", "signal_at": order["signal_at"], "budget": s["position"]["budget"]}
        if not s["position"] and not s["queued"] and not just_exited:
            pending = s["pending"]
            if pending:
                age = stamp - pending["at"]
                if 0 < age <= 3 * HOUR and pending["level"] <= price <= pending["level"] * 1.002:
                    s["queued"], s["pending"] = {"signal_at": stamp}, None
                    event = {"action": "retest_detected", "level": pending["level"]}
                elif price < pending["level"] or age >= 3 * HOUR:
                    s["pending"] = None
                    event = {"action": "retest_cancelled", "level": pending["level"]}
            if not s["pending"] and not s["queued"] and event is None and price > level * 1.01:
                if name == BRANCHES[0]:
                    s["queued"] = {"signal_at": stamp}
                else:
                    s["pending"] = {"at": stamp, "level": level}
                event = {"action": "breakout_detected", "level": level}
        if event:
            s["events"] = [*s["events"][-79:], {"stamp": stamp, "observed_close": price, **event}]
    return {**ledger, "last": stamp}
