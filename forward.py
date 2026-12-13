"""Prospective spot-only experiment. No private API or orders."""
import json, math, time, urllib.request
from pathlib import Path
from decimal import Decimal
from historical_lab import candles
from directional import adaptive
from treasury import ACCOUNTING_VERSION, Treasury, money
from collection import PAIRS, closed_candles, record, save
from guardian import budget as risk_budget, daily_block, token_gate
from desk import authorize, execute
from shadow_skeptic import inspect as shadow_inspect

COST = Decimal("0.003")
MIN_CYCLE_SECONDS = 1800
def step(state, stamp, price, signal, pair="XBTEUR"):
    if not math.isfinite(price) or price<=0: raise ValueError("Invalid quote")
    if stamp<=state.get("last",0): return state
    t=Treasury(**{k:Decimal(v) for k,v in state["treasury"].items() if k in ("capital","reserve","payable","paid","deficit")},halted=state["treasury"]["halted"])
    pos=state.get("position")
    event={"pair":pair,"timestamp":stamp,"price":price,"signal":signal,"action":"cash"}
    if pos:
        if pos.get("pair","XBTEUR")!=pair: raise ValueError("Position pair mismatch")
        ratio = Decimal(str(price)) / Decimal(str(pos["price"]))
        pnl = money(Decimal(str(pos["budget"])) * (ratio * (1 - COST) / (1 + COST) - 1))
        t.settle(pnl)
        event.update(
            action="close", net=str(pnl), accounting_version=ACCOUNTING_VERSION,
            reason="stop_loss" if ratio <= Decimal(".75") else "scheduled_exit",
            expected_minimum_seconds=MIN_CYCLE_SECONDS,
            held_seconds=stamp - pos["opened"],
        )
        pos=None
    elif signal==1 and not t.halted and t.capital>=Decimal("10") and t.deficit<Decimal("2") and not daily_block(state["events"],stamp):
        budget=float(risk_budget(t.capital))
        pos={"pair":pair,"price":price,"budget":budget,"opened":stamp}
        event.update(action="open",budget=budget)
    state.update(last=stamp,position=pos,treasury=t.snapshot())
    state["events"].append(event)
    return state

def main():
    path=Path("docs/forward.json")
    state=json.loads(path.read_text()) if path.exists() else {"mode":"paper_only","treasury":Treasury().snapshot(),"events":[]}
    if state["mode"]!="paper_only": raise ValueError("Invalid mode")
    observations = {}
    diagnostics = {}
    previous = state.get("collection", {})
    last_valid = previous.get("last_valid", {})
    legacy_last = state.get("last", 0)
    for pair in PAIRS:
        try:
            rows=candles(pair)
            candle_at, prices = closed_candles(rows, int(time.time()), 100)
            if candle_at < last_valid.get(pair, {}).get("candle_at", 0):
                raise ValueError("Older candles")
            score=(sum(prices[-5:])/5)/(sum(prices[-20:])/20)-1
            with urllib.request.urlopen("https://api.kraken.com/0/public/Ticker?pair="+pair,timeout=25) as response:
                d=json.load(response)
            if d.get("error"): raise ValueError("Ticker error")
            q=next(iter(d["result"].values()))
            bid,ask=float(q["b"][0]),float(q["a"][0])
            if not 0<bid<=ask or not math.isfinite(ask): raise ValueError("Invalid spread")
            quoted_at = int(time.time())
            if quoted_at < last_valid.get(pair, {}).get("data_at", legacy_last):
                raise ValueError("Quote precedes last valid observation")
            if quoted_at == last_valid.get(pair, {}).get("data_at"):
                diagnostics[pair] = {"status": "unchanged"}
                continue
            observations[pair] = {
                "bid": bid, "ask": ask, "score": score, "signal": adaptive(prices),
                "candle_at": candle_at, "data_at": quoted_at, "collected_at": quoted_at,
            }
            diagnostics[pair] = {"status": "ok"}
        except Exception as exc:
            diagnostics[pair] = {"status": "error", "reason": str(exc) if isinstance(exc, ValueError) else type(exc).__name__}
    stamp = int(time.time())
    success = record(state, "observed_at", stamp, observations, diagnostics)
    if observations:
        state["observations"] = state["collection"]["last_valid"]
    state["exit_policy"] = {
        "rule": "next_eligible_quote_for_position_pair",
        "minimum_cycle_seconds": MIN_CYCLE_SECONDS,
        "stop_loss_observed_only": True,
    }
    pos=state.get("position")
    audit = None
    if pos:
        pair = pos.get("pair", "XBTEUR")
        quote = observations.get(pair)
        if diagnostics[pair]["status"] == "error":
            gap = state.setdefault("position_collection_gap", {"first_at": stamp, "attempts": 0})
            if gap.get("last_at") != stamp:
                gap.update(last_at=stamp, attempts=gap["attempts"] + 1)
        if quote and quote["data_at"] - legacy_last >= MIN_CYCLE_SECONDS:
            step(state, quote["data_at"], quote["bid"], quote["signal"], pair)
            gap = state.pop("position_collection_gap", None)
            state["events"][-1]["collection_gap"] = gap
    else:
        eligible = {p: q for p, q in observations.items() if q["data_at"] - legacy_last >= MIN_CYCLE_SECONDS}
        if eligible:
            pair = max(eligible, key=lambda p: eligible[p]["score"])
            q = eligible[pair]
            decision_at = q["data_at"]
            audit = authorize(state, eligible, PAIRS, decision_at)
            if not execute(audit, state, decision_at, step):
                step(state, decision_at, q["ask"], 0, pair)
            state.setdefault("desk_audit", []).append(audit)
            state["desk_audit"] = state["desk_audit"][-200:]
    # Passive receipt, after all existing strategy decisions; it can never gate the desk.
    try:
        shadow = shadow_inspect(stamp=stamp, observations=observations, diagnostics=diagnostics,
                                audit=audit, was_open=bool(pos), fee=COST)
    except Exception as exc:
        shadow = {"version":1,"mode":"paper_shadow_only","timestamp":stamp,
                  "entries":{},"status":"unavailable","error":type(exc).__name__}
    state["shadow_skeptic"] = shadow
    history = state.get("shadow_skeptic_history", [])
    if not isinstance(history, list): history = []
    state["shadow_skeptic_history"] = [*history[-99:], shadow]
    state["risk"]={"max_position_pct":2,"daily_loss_cap_eur":1,"daily_blocked":daily_block(state["events"],stamp),"stop_loss_pct":25,"stop_loss_observed_only":True}
    # Join discovery and security evidence by token address; unknown never approves.
    cohort_path=Path("docs/early_bird.json")
    security_path=Path("docs/status.json")
    try:
        cohort=json.loads(cohort_path.read_text()).get("tokens",{})
        security=json.loads(security_path.read_text())
        from datetime import datetime
        checked=datetime.fromisoformat(security["timestamp"].replace("Z","+00:00")).timestamp()
        checks={o.get("address"):o for o in security.get("observations",[])}
        candidates=[]
        for address,token in cohort.items():
            samples=token.get("samples",[])
            if not samples or stamp-samples[-1]["time"]>3600: continue
            evidence=checks.get(address,{}) if 0<=stamp-checked<=3600 else {}
            candidates.append({"address":address,"decision":"skip","reason":"Security or AI evidence incomplete" if not token_gate(evidence) else "Token execution simulator not yet connected"})
        state["token_review"]={"timestamp":stamp,"candidates":candidates,"approved_orders":0}
    except (OSError,ValueError,KeyError,TypeError):
        state["token_review"]={"timestamp":stamp,"candidates":[],"approved_orders":0,"reason":"Discovery or security evidence unavailable"}
    state["limitations"]=["BTC ETH SOL spot only; observed bid/ask plus assumed 0.3% per side","Single shared capital; one position at a time; strongest positive trend","No actual fills or automatic payouts; closes at the next eligible quote for the open pair"]
    save(path, state)
    return success

if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
