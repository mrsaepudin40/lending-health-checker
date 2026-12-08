# Lending Health Checker

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Python 3](https://img.shields.io/badge/python-3-blue)](scripts/check.py)
[![API key: not required](https://img.shields.io/badge/API%20key-not%20required-brightgreen)](reference/lending-rules.md)

Check a DeFi lending position's liquidation risk — health factor, how far collateral can fall before liquidation, projected health at your expected price move, interest accrual over your horizon, net carry (supply yield minus borrow cost), oracle staleness, and audit risk — scored 0 to 100, with a **SAFE**, **WATCH**, or **ACT NOW** verdict.

No network calls. No API key. Python 3 standard library only.

## Quick start

```bash
python3 scripts/check.py --input snapshot.json --output report.json
```

Example output:

```
MOON->USDT on MoonLend (BSC): 5/100 — ACT NOW
Health factor 0.83, LTV 90.0% (threshold 75%), net carry $-2,025.00/yr, $-499.32 over 90d
HARD BLOCKER: Health factor 0.83 is at or below 1.00 — the position is already liquidatable.
HARD BLOCKER: Oracle price is 180 minutes old (> 60) — the shown health factor may not be the one liquidation uses.
-35 [health_critical] Health factor 0.83 — one small dip liquidates.
```

## How it works

1. Gather position facts (collateral/debt USD, liquidation threshold, borrow/supply APR, horizon, expected collateral move, audit, oracle age) into one JSON snapshot — see `reference/lending-rules.md`.
2. Run `scripts/check.py`; it computes health factor, LTV, collateral drop to liquidation, projected health, health after interest accrual, and net carry, scores the position, and writes a JSON report.
3. Read the verdict before acting: **SAFE** (90–100), **WATCH** (60–89), or **ACT NOW** (0–59, or any hard blocker).

Hard blockers — any one ends the check at ACT NOW:
- Health factor at or below 1.00 (already liquidatable)
- Projected health at or below 1.00 at your expected collateral move
- Borrow interest alone pushes health to 1.00 within your horizon
- Oracle price older than 60 minutes

Deductions — score starts at 100:

| Deduction | Flag |
| --- | --- |
| −35 / −25 / −15 / −5 | Health factor <1.10 / <1.25 / <1.50 / <2.00 |
| −15 / −5 | Projected health <1.10 / 1.10–1.25 at expected move |
| −10 | Negative carry (borrow cost beats supply yield) |
| −20 / −10 | Borrow APR over 50% / over 20% |
| −15 | Protocol not audited |
| −10 | Oracle price 15–60 minutes old |
| −10 / −5 | Liquidation penalty over 10% / over 5% |
| −10 | No spare funds to top up |
| −5 | Volatile collateral |

## Examples

- `examples/sample-safe.json` — USDC/USDT, health 2.12, positive carry → **100/100, SAFE**.
- `examples/sample-watch.json` — BNB/USDT, health 1.33, negative carry → **65/100, WATCH**.
- `examples/sample-act-now.json` — MOON/USDT, health 0.83, stale oracle, unaudited → **5/100, ACT NOW**.

Each example's verified report is `examples/sample-report-*.json`. Sample data is invented, not a real position.

## License

MIT — see [LICENSE](LICENSE).
