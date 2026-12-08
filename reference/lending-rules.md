# Lending rules — schema, formulas, weights

No network, no API key. The agent gathers facts from the
protocol page/docs; `scripts/check.py` only scores the
snapshot. Never invent a threshold, APR, or health factor.

## Snapshot schema

Required:
- `protocol`, `chain` — strings, e.g. `"ExampleLend"`, `"BSC"`.
- `collateral_token`, `debt_token` — strings.
- `collateral_type` — `"stable"` or `"volatile"`.
- `collateral_usd`, `debt_usd` — numbers; collateral > 0, debt >= 0.
- `liquidation_threshold_pct` — e.g. `80` means liquidation
  starts when debt passes 80% of collateral value.
- `borrow_apr_pct`, `supply_apr_pct` — current APRs.
- `horizon_days` — how long the position must survive.
- `expected_collateral_price_change_pct` — your scenario,
  e.g. `-20` = collateral falls 20%. Label scenarios as such.
- `audited` — boolean.

Optional (missing = no deduction, listed in `unknown_facts`):
- `oracle_age_minutes` — age of the price the protocol uses.
- `liquidation_penalty_pct` — penalty taken at liquidation.
- `can_top_up` — spare funds available to add collateral.

## Formulas

- Health factor = collateral_usd × threshold% / debt_usd.
  Below 1.00 the position is liquidatable. No debt = no
  health factor and nothing to liquidate.
- LTV % = debt_usd / collateral_usd × 100.
- Collateral drop to liquidation % = (1 − 1/health) × 100.
- Projected health = health × (1 + expected change %/100).
- Health after interest = collateral × threshold% /
  (debt × (1 + borrow APR% × horizon days/36500)).
  Interest accrues even when price is flat.
- Net carry $/yr = collateral × supply APR% − debt × borrow APR%.
  Horizon carry = annual carry × horizon days/365.

## Hard blockers (any one → ACT NOW)

- Health factor <= 1.00.
- Projected health <= 1.00 at the expected move (when
  current health is still above 1.00).
- Interest accrual alone pushes health <= 1.00 in horizon.
- Oracle price older than 60 minutes.

## Deductions (start at 100, floor 0)

| Deduction | Flag |
| --- | --- |
| −35 / −25 / −15 / −5 | Health <1.10 / <1.25 / <1.50 / <2.00 |
| −15 / −5 | Projected health <1.10 / 1.10–1.25 |
| −10 | Negative carry |
| −20 / −10 | Borrow APR >50% / >20% |
| −15 | Not audited |
| −10 | Oracle 15–60 minutes old |
| −10 / −5 | Liquidation penalty >10% / >5% |
| −10 | Cannot top up |
| −5 | Volatile collateral (with debt) |

## Verdict bands

- **SAFE** 90–100, no hard blocker.
- **WATCH** 60–89, no hard blocker — plan a top-up/repay
  trigger price before you need it.
- **ACT NOW** 0–59 or any hard blocker — top up or repay
  first; do not wait for a better price.

## Limits

One collateral, one debt asset, linear interest, no
partial-liquidation or close-factor modelling, no
correlated-collateral effects. Re-check the live health
factor immediately before acting; a snapshot ages fast.
