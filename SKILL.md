---
name: lending-health-checker
description: Check a DeFi lending position's liquidation risk — health factor, collateral drop to liquidation, projected health at an expected price move, interest accrual over the horizon, net carry (supply yield minus borrow cost), oracle staleness, and audit risk — with a SAFE, WATCH, or ACT NOW verdict. No network, no API key.
summary: Read a lending snapshot against health factor, liquidation distance, carry, and oracle freshness, score it 0 to 100, and say plainly whether the position is safe, needs watching, or needs action now.
version: 1.0.0
tags: [lending, health-factor, liquidation, borrow, collateral, DeFi, crypto, onchain, BSC, EVM]
keywords: [is my lending position safe, health factor check, liquidation price distance, should I repay or top up, borrow APR vs supply APR]
use_cases:
  - Decide whether to top up collateral, repay debt, or leave a position alone
  - See how far collateral can fall before liquidation, in percent
  - Catch liquidation-by-interest-accrual before the horizon ends
  - Tell positive carry from a position that bleeds every day
docs_url: https://github.com/mrsaepudin40/lending-health-checker
---

# Lending Health Checker

Check a lending position before it checks you: health
factor, LTV versus liquidation threshold, how far
collateral can fall before liquidation, projected
health at your expected price move, interest accrual
over the horizon, net carry, oracle staleness, and
audit risk — scored 0 to 100, verdict **SAFE**,
**WATCH**, or **ACT NOW**.

Use when the user asks whether a borrow position is
safe, how close liquidation is, or whether to repay /
top up. Do NOT use it for staking yield
(stake-yield-checker), LP positions
(lp-position-checker), or a swap quote
(swap-quote-checker). This answers one question: how
much room does *this position* have before liquidation?

## What this skill does NOT do

It never borrows, repays, supplies, withdraws, or
approves anything. Every state-changing action needs
the user's explicit instruction for that exact
protocol, asset, amount, and time. It never fetches
prices, APRs, or health factors itself; the agent
gathers facts from the protocol page/docs and the
checker only scores the snapshot. A verdict is not a
promise price or APR will hold — liquidation can move
faster than any snapshot.

## Requirements

Python 3, terminal, read/write access. No network, no
API key, nothing to install. `scripts/check.py` is
standard library only.

## Workflow

### 1. Gather the lending snapshot
Build one JSON object per `reference/lending-rules.md`:
`protocol`, `chain`, `collateral_token`,
`collateral_type` (`stable`/`volatile`),
`collateral_usd`, `debt_token`, `debt_usd`,
`liquidation_threshold_pct`, `borrow_apr_pct`,
`supply_apr_pct`, `horizon_days`,
`expected_collateral_price_change_pct` (e.g. `-20` =
collateral falls 20%), `audited`, and optionally
`oracle_age_minutes`, `liquidation_penalty_pct`,
`can_top_up`.

Missing optional facts score no deduction and are
listed under `unknown_facts`. Refuse non-JSON or
snapshots missing required fields. Never invent a
health factor, threshold, or APR — read them from the
protocol, and ask the user for their expected move or
test scenarios (e.g. -10%, -30%) labelled as such.
Offer `examples/sample-safe.json` as an invented test
first when there is no real snapshot.

### 2. Run the checker
```bash
python3 scripts/check.py --input snapshot.json --output report.json
```
It reads only the input file, makes no network calls.
On error, report it exactly; do not hand-write a report.

### 3. Present and get the go-ahead
Report verdict + score, every hard blocker, every flag
with deduction, green flags, unknown facts, and the
math: health factor, LTV vs threshold, collateral drop
to liquidation, projected health, health after interest
accrual, net carry per year and over the horizon.
ACT NOW means top up or repay before anything else —
do not wait for a better price. Re-check the live
health factor right before acting. Get explicit
go-ahead first.

### 4. Execute and verify
Only after explicit instruction, act only on the named
protocol/asset/amount, then read the position back and
confirm the new health factor. On revert, stop and
report; do not retry by changing inputs.

## Files
- `SKILL.md` — this workflow.
- `scripts/check.py` — checker, `--input` / `--output`.
- `reference/lending-rules.md` — schema, formulas,
  weights, hard blockers, verdict bands.
- `examples/sample-safe.json` — invented USDC/USDT,
  health 2.12 → **100/100 SAFE**.
- `examples/sample-watch.json` — invented BNB/USDT,
  health 1.33, negative carry → **65/100 WATCH**.
- `examples/sample-act-now.json` — invented MOON/USDT,
  health 0.83, stale oracle → **5/100 ACT NOW**.
Each has its verified `sample-report-*.json`.

## Provenance
From real lending practice: the advertised borrow APR
means nothing until health factor, liquidation
distance, and carry are put in dollars and percent;
interest accrual liquidates quiet positions; a stale
oracle makes the displayed health factor fiction.
Repaying early is cheap, liquidation penalty is not.
