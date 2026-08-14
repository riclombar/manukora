"""Business rules explicitly supplied by Manukora.

Nothing in this file is inferred. Every rule here traces back to a statement in the
practical brief, and each is kept small and separately inspectable so a reviewer can
check it against the brief line by line.
"""

from __future__ import annotations

# --- Rule constants (all from the brief) -------------------------------------

#: SKUs whose name starts with this launched mid-January 2026, so M1 is a partial
#: month and trend must be assessed from M2.
BIOACTIVE_PREFIX = "Bioactive Blend"

#: Premium price point and longer supplier lead times: 3 months, not the usual 2.
EXTENDED_COVER_TARGETS = {"Manuka Honey MGO 1700+ 100g": 3.0}

#: Being phased out in Q2 2026: flag stockout risk, but do not treat as a normal
#: reorder candidate.
PHASE_OUT_SKUS = {"Propolis Tincture 30ml"}

#: The brief's exception threshold for a phase-out SKU: reorder only if cover drops
#: below 30 days.
PHASE_OUT_REORDER_THRESHOLD_DAYS = 30.0

#: Implementation choice, not a Manukora rule: months are converted to days at a
#: flat 30 days per month so the 30-day threshold above is comparable to a
#: cover figure expressed in months.
DAYS_PER_MONTH = 30.0

#: Implementation choice, not a Manukora rule: a demand change within +/- this many
#: percent is reported as flat rather than as a direction.
FLAT_TREND_THRESHOLD_PERCENT = 2.0


# --- Rule helpers used during metric calculation ------------------------------


def is_bioactive_blend(sku: str) -> bool:
    return sku.startswith(BIOACTIVE_PREFIX)


def is_phase_out(sku: str) -> bool:
    return sku in PHASE_OUT_SKUS


def trend_baseline_month(sku: str) -> str:
    """Which month the trend is measured from.

    Bioactive Blends launched mid-January 2026, so M1 is not a comparable month.
    """
    return "M2" if is_bioactive_blend(sku) else "M1"


def effective_target_months_cover(sku: str, supplied_target: float) -> float:
    """The target cover the business actually wants for this SKU.

    Normally the value supplied in the extract. MGO 1700+ 100g is overridden to 3
    months regardless of what the extract says, so the rule holds even if a future
    extract carries the standard 2-month default.
    """
    return EXTENDED_COVER_TARGETS.get(sku, supplied_target)


# --- Reorder rules ------------------------------------------------------------


def apply_reorder_rules(
    sku: str,
    *,
    stock_cover_months: float | None,
    stock_cover_days: float | None,
    target_months_cover: float,
) -> dict:
    """Deterministic reorder eligibility flags.

    This intentionally stops at *eligibility*. It does not rank SKUs and does not
    compute a priority score: weighing revenue at stake against trend and cover is
    business judgment, and is left to the synthesis layer so the reasoning stays
    visible instead of being buried in an arbitrary formula.
    """
    rules_applied: list[str] = []

    phase_out = is_phase_out(sku)
    if phase_out:
        rules_applied.append("phase_out_q2_2026")
    if sku in EXTENDED_COVER_TARGETS:
        rules_applied.append("extended_target_cover_3_months")
    if is_bioactive_blend(sku):
        rules_applied.append("bioactive_trend_from_m2")

    # Cover is undefined when current demand is zero. We cannot assess a target we
    # cannot measure against, so nothing is flagged and the SKU is marked for review.
    if stock_cover_months is None:
        return {
            "is_phase_out": phase_out,
            "below_target_cover": None,
            "reorder_candidate": False,
            "reorder_suppressed_by_rule": False,
            "phase_out_urgent_reorder": False,
            "phase_out_risk": False,
            "needs_manual_review": True,
            "rules_applied": rules_applied,
        }

    below_target = stock_cover_months < target_months_cover

    if phase_out:
        # Brief: deprioritize reorder unless cover drops below 30 days, but still
        # flag stockout risk before the Q2 2026 phase-out completes.
        urgent = stock_cover_days < PHASE_OUT_REORDER_THRESHOLD_DAYS
        return {
            "is_phase_out": True,
            "below_target_cover": below_target,
            "reorder_candidate": urgent,
            "reorder_suppressed_by_rule": below_target and not urgent,
            "phase_out_urgent_reorder": urgent,
            "phase_out_risk": below_target,
            "needs_manual_review": False,
            "rules_applied": rules_applied,
        }

    return {
        "is_phase_out": False,
        "below_target_cover": below_target,
        "reorder_candidate": below_target,
        "reorder_suppressed_by_rule": False,
        "phase_out_urgent_reorder": False,
        "phase_out_risk": False,
        "needs_manual_review": False,
        "rules_applied": rules_applied,
    }
