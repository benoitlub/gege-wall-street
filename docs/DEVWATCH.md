# DevWatch: research-only wallet anomaly alerts

This module adds a **pure, read-only** comparison function to GG Wall Street.
It does not change the existing BTC/ETH/SOL paper portfolio, broker logic,
position limits, or trading frequency. It does not call Grok or any paid API.

```python
from devwatch import compare
result = compare(verified_entry_snapshot, verified_current_snapshot, now=collection_time)
# status: "unverified" | "clear" | "warning"
# paper_exit_suggested is a research flag, NEVER an execution command.
```

Required fields in **both** snapshots:
- `mint`, `creator_wallet`, `observed_at`
- `supply_raw`, `creator_balance_raw`, `pool_liquidity_usd`
- `top_holders_raw`: mapping of the *same* up-to-ten actual **owner wallets** at entry and follow-up. Include every original owner, even if its later balance is zero.
- `verified.creator_ownership`, `verified.holder_ownership`, `verified.pool_liquidity`: all must be explicit `true` assertions from a trusted collector, **not inferred** from token-account addresses or labels.

Thresholds drawn from the shared article, treated as **investigative alerts**, not price predictions:
- Creator balance declines at least 20% if initially holding at least 0.5% of supply.
- Combined balances of the entry holders decline by at least 25%.
- Three or more entry holders reach zero.
- Pool USD liquidity falls by at least 30%.

Missing ownership proofs, holder records, non-finite numbers, changed supply,
inconsistent identity or stale current data produce `unverified`, **not** an
entry or exit. Always provide `now` for timestamp freshness enforcement.
A wallet moving tokens is **not proof** of a sale: investigate swaps, transfers,
LP migrations, mint/freeze authorities and available sell-side liquidity.

## Deliberately not connected to the active runtime

The existing `observer.py` cannot establish creator ownership, true wallet-level
top holders, or LP lock verification, and rightly rejects unverified tokens.
Do not set `verified` flags to true merely to bypass this safeguard.
Before runtime integration, implement a separately tested, rate-limited collector
with source provenance and timestamps; persist entry snapshots; report the
alerts in the research dashboard; simulate exits using realistic observed
bid/ask, liquidity, slippage and costs. Preserve paper-only mode.

Tests: `python -m unittest -v test_devwatch.py`.
