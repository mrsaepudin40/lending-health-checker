#!/usr/bin/env python3
"""Check a lending position's liquidation risk from a supplied snapshot.

Standard library only. No network, no API key. Reads one JSON snapshot,
scores it 0-100, writes a JSON report and prints a short summary.
"""
import argparse
import json
import sys

REQUIRED = [
    "protocol", "chain", "collateral_token", "collateral_type",
    "collateral_usd", "debt_token", "debt_usd",
    "liquidation_threshold_pct", "borrow_apr_pct", "supply_apr_pct",
    "horizon_days", "expected_collateral_price_change_pct", "audited",
]
OPTIONAL = ["oracle_age_minutes", "liquidation_penalty_pct", "can_top_up"]


def num(data, key):
    v = data[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError(f"{key} must be a number")
    return float(v)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    args = ap.parse_args()

    try:
        with open(args.input, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"error: cannot read input: {e}", file=sys.stderr)
        return 2
    if not isinstance(data, dict):
        print("error: input must be a JSON object", file=sys.stderr)
        return 2
    missing = [k for k in REQUIRED if k not in data]
    if missing:
        print(f"error: missing required fields: {', '.join(missing)}", file=sys.stderr)
        return 2
    if data["collateral_type"] not in ("stable", "volatile"):
        print("error: collateral_type must be 'stable' or 'volatile'", file=sys.stderr)
        return 2
    if not isinstance(data["audited"], bool):
        print("error: audited must be true or false", file=sys.stderr)
        return 2

    try:
        collateral = num(data, "collateral_usd")
        debt = num(data, "debt_usd")
        threshold = num(data, "liquidation_threshold_pct")
        borrow_apr = num(data, "borrow_apr_pct")
        supply_apr = num(data, "supply_apr_pct")
        horizon = num(data, "horizon_days")
        expected_change = num(data, "expected_collateral_price_change_pct")
        oracle_age = num(data, "oracle_age_minutes") if "oracle_age_minutes" in data else None
        penalty = num(data, "liquidation_penalty_pct") if "liquidation_penalty_pct" in data else None
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    if collateral <= 0 or debt < 0 or not (0 < threshold <= 100) or horizon <= 0:
        print("error: collateral_usd/horizon_days must be > 0, debt_usd >= 0, "
              "liquidation_threshold_pct in (0, 100]", file=sys.stderr)
        return 2

    unknown = [k for k in OPTIONAL if k not in data]
    flags, green, blockers = [], [], []
    score = 100

    def deduct(points, code, msg):
        nonlocal score
        score -= points
        flags.append({"code": code, "deduction": points, "message": msg})

    if debt == 0:
        health = None
        ltv = 0.0
        drop_to_liq = None
        projected_health = None
        green.append("No debt: nothing to liquidate.")
    else:
        health = collateral * (threshold / 100.0) / debt
        ltv = debt / collateral * 100.0
        drop_to_liq = (1.0 - 1.0 / health) * 100.0 if health > 0 else None
        projected_health = health * (1.0 + expected_change / 100.0)

        if health <= 1.0:
            blockers.append(
                f"Health factor {health:.2f} is at or below 1.00 — the position "
                "is already liquidatable.")
        if projected_health <= 1.0 and health > 1.0:
            blockers.append(
                f"At the expected collateral move of {expected_change:g}%, health "
                f"factor falls to {projected_health:.2f} (<= 1.00) — liquidation "
                "inside your own scenario.")
        if oracle_age is not None and oracle_age > 60:
            blockers.append(
                f"Oracle price is {oracle_age:g} minutes old (> 60) — the shown "
                "health factor may not be the one liquidation uses.")

        if health < 1.10:
            deduct(35, "health_critical", f"Health factor {health:.2f} — one small dip liquidates.")
        elif health < 1.25:
            deduct(25, "health_thin", f"Health factor {health:.2f} — thin buffer.")
        elif health < 1.50:
            deduct(15, "health_moderate", f"Health factor {health:.2f} — moderate buffer.")
        elif health < 2.00:
            deduct(5, "health_ok", f"Health factor {health:.2f} — adequate, not roomy.")
        else:
            green.append(f"Health factor {health:.2f} (>= 2.00).")

        if drop_to_liq is not None and drop_to_liq > 0:
            green.append(f"Collateral can fall {drop_to_liq:.1f}% before liquidation.")

        if 1.0 < projected_health < 1.10:
            deduct(15, "projected_health_critical",
                   f"Projected health factor {projected_health:.2f} at the expected move.")
        elif 1.10 <= projected_health < 1.25:
            deduct(5, "projected_health_thin",
                   f"Projected health factor {projected_health:.2f} at the expected move.")

        # Interest accrual over the horizon erodes health even if price is flat.
        debt_end = debt * (1.0 + borrow_apr / 100.0 * horizon / 365.0)
        health_end = collateral * (threshold / 100.0) / debt_end if debt_end > 0 else None
        if health_end is not None and health_end <= 1.0 < health:
            blockers.append(
                f"Borrow interest alone ({borrow_apr:g}% APR over {horizon:g} days) "
                f"pushes health factor to {health_end:.2f} — liquidation by accrual.")
    if debt == 0:
        debt_end, health_end = 0.0, None

    annual_net = collateral * supply_apr / 100.0 - debt * borrow_apr / 100.0
    horizon_net = annual_net * horizon / 365.0
    if debt > 0 and annual_net < 0:
        deduct(10, "negative_carry",
               f"Negative carry: supply earns ${collateral * supply_apr / 100.0:,.2f}/yr "
               f"but debt costs ${debt * borrow_apr / 100.0:,.2f}/yr (net ${annual_net:,.2f}/yr).")
    elif debt > 0:
        green.append(f"Positive carry ${annual_net:,.2f}/yr.")
    if borrow_apr > 50:
        deduct(20, "borrow_apr_extreme", f"Borrow APR {borrow_apr:g}% — debt grows fast.")
    elif borrow_apr > 20:
        deduct(10, "borrow_apr_high", f"Borrow APR {borrow_apr:g}% is high.")

    if data["collateral_type"] == "volatile" and debt > 0:
        deduct(5, "volatile_collateral", "Volatile collateral: health factor moves with price.")
    if not data["audited"]:
        deduct(15, "unaudited", "Protocol/venue not audited.")
    if oracle_age is not None and 15 < oracle_age <= 60:
        deduct(10, "oracle_stale", f"Oracle price is {oracle_age:g} minutes old.")
    if penalty is not None and penalty > 10:
        deduct(10, "penalty_high", f"Liquidation penalty {penalty:g}% is steep.")
    elif penalty is not None and penalty > 5:
        deduct(5, "penalty_moderate", f"Liquidation penalty {penalty:g}%.")
    if data.get("can_top_up") is False and debt > 0:
        deduct(10, "cannot_top_up", "No spare funds to top up collateral in a dip.")

    score = max(0, min(100, score))
    if blockers or score < 60:
        verdict = "ACT NOW"
    elif score < 90:
        verdict = "WATCH"
    else:
        verdict = "SAFE"

    report = {
        "protocol": data["protocol"],
        "chain": data["chain"],
        "collateral_token": data["collateral_token"],
        "debt_token": data["debt_token"],
        "score": score,
        "verdict": verdict,
        "health_factor": round(health, 4) if health is not None else None,
        "projected_health_factor": round(projected_health, 4) if projected_health is not None else None,
        "health_factor_after_interest": round(health_end, 4) if health_end is not None else None,
        "ltv_pct": round(ltv, 2),
        "liquidation_threshold_pct": threshold,
        "collateral_drop_to_liquidation_pct": round(drop_to_liq, 2) if drop_to_liq is not None else None,
        "annual_net_carry_usd": round(annual_net, 2),
        "horizon_net_carry_usd": round(horizon_net, 2),
        "hard_blockers": blockers,
        "flags": flags,
        "green_flags": green,
        "unknown_facts": unknown,
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")

    hf = f"{health:.2f}" if health is not None else "n/a (no debt)"
    print(f"{data['collateral_token']}->{data['debt_token']} on {data['protocol']} "
          f"({data['chain']}): {score}/100 — {verdict}")
    print(f"Health factor {hf}, LTV {ltv:.1f}% (threshold {threshold:g}%), "
          f"net carry ${annual_net:,.2f}/yr, ${horizon_net:,.2f} over {horizon:g}d")
    for b in blockers:
        print(f"HARD BLOCKER: {b}")
    for fl in flags:
        print(f"-{fl['deduction']} [{fl['code']}] {fl['message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
