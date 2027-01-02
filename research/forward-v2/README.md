# Forward V2 — laboratoire isolé

Only research; no actual or simulated order, no portfolio writes, no automatic promotion. Existing Forward, the championship, the capital-sizing experiment and the Academy branch remain unchanged.

## Reproduce the first diagnostic

- Fetch the frozen gzip `research/academy/first-source.json.gz` from Academy PR #28 at commit `e07584f873358063a7441e804ad83bc5332ce041` (Git blob `3afd0114e28fe9d1502da78126fa18dc8bfa57ad`).
- Obtain the read-only `docs/forward.json` snapshot at main commit `6f2810298c6c3822de7baa6f466335d94ad6792e`.
- `WALL_FEUCH_ARCHIVE=archive.json.gz python -m unittest -v test_forward_v2`
- `python forward_v2.py --archive archive.json.gz --audit forward.json --audit-source-commit 6f2810298c6c3822de7baa6f466335d94ad6792e`

The frozen archive is already revealed. Training, screening and test each occupy 240 contiguous hourly bars; indicators warm up inside each block. The test only reports evidence and does not tune parameters. Entry is next hourly open, exit the same bar close; transaction costs are assumed, not historical fill quotes. Each asset and rule is independent. The sensitivity table removes extra slippage and uses a small hypothetical spread, and also compares gross returns; these are not orders or capital returns. Do not select or promote a model solely from this old sample.

## Roles

- Scout: three non-optimized fixed candidate rules (current trend, breakout, rebound).
- Gauss research: EWMA hourly volatility, empirical conditional probability of profitable next-hour moves; existing 5-minute USD Gauss is **not** substituted for this EUR/hourly predictor.
- Sceptik: training/validation/test gates, minimum 30 observations, nominal lower bounds and Brier reference; explicit abstention when data or evidence is lacking. These screens do not prove profitability.
- Guardian: caps gross realized loss at 1% daily, 5% cumulative initial capital; conservative all-inclusive hypothetical notional cap and volatility-sensitive size. No netting losses against gains. A 20 EUR account can therefore risk at most 0.20 EUR in a single position; risk rules are for isolated research, not installed into Forward.
- Cadence: reject stale/duplicate quotes, insufficient or noncontiguous candles and gaps over 90 min; report actual gaps. This does **not** fix GitHub scheduling or recreate missing observations.

Optional manual observation with public Kraken endpoints: `python forward_v2.py --archive archive.json.gz --capture --previous UNIX_TIMESTAMP` (0 only for first observation). It writes to stdout only, uses the existing historical/collection modules, and does not create tickets, trades or persistent positions. The 20 EUR risk example assumes a fresh shadow account; it is not the championship balance. A credible prospective qualification requires a new separately timestamped ledger, future outcomes and a cadence monitor. No such schedule is enabled here.

## Limits

No historical quote book, venue minimums or fill assurance. Nominal intervals ignore serial dependence and multiple testing; sample is small and historical. Forward V2 does not modify Forward or replace its actual loss caps or scheduler. A separate review is required before any operational integration.
