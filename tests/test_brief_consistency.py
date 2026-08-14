"""Consistency checks between the generated brief and the deterministic analysis.

The brief is written by a language model, so it is verified rather than trusted. These
checks are what let the README claim every figure traces back to `analysis.json`: they
catch invented numbers, missing sections, business-rule violations in the narrative, and
length drift.

They run against the committed brief in `output/`. If no brief has been generated yet,
they skip rather than fail.
"""

from __future__ import annotations

import json
import re

import pytest

from src.generate_brief import ANALYSIS_JSON, BRIEF_OUTPUT, REQUIRED_SECTIONS

#: The hard limit stated in prompts/production_prompt.md. The code ceiling in
#: generate_brief.py is deliberately looser; this asserts the stricter promise.
PROMPT_WORD_LIMIT = 900

#: Figures in the brief are rounded for readability, so a quoted value must land within
#: this distance of a value the deterministic layer actually computed.
ROUNDING_TOLERANCE = 0.06


@pytest.fixture(scope="module")
def brief() -> str:
    if not BRIEF_OUTPUT.exists():
        pytest.skip("No brief generated yet; run python -m src.generate_brief")
    return BRIEF_OUTPUT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def analysis() -> dict:
    return json.loads(ANALYSIS_JSON.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def computed_values(analysis) -> list[float]:
    """Every number the deterministic layer produced, in the units the brief quotes."""
    values: list[float] = []
    for sku in analysis["skus"]:
        values.extend(
            v
            for v in (
                sku["revenue_opportunity_usd"] / 1000,  # brief quotes $K
                sku["revenue_opportunity_usd"],
                sku["trend_percent"],
                sku["stock_cover_months"],
                sku["stock_cover_days"],
                sku["projected_cover_after_arrival_months"],
                sku["current_monthly_demand"],
                sku["units_on_order"],
                sku["target_months_cover"],
                sku["retail_price_usd"],
                sku["stock_on_hand"],
            )
            if v is not None
        )
    return values


def _traces_to_analysis(value: float, computed: list[float]) -> bool:
    return any(abs(value - c) <= ROUNDING_TOLERANCE for c in computed)


def test_all_required_sections_present(brief):
    missing = [section for section in REQUIRED_SECTIONS if section not in brief]
    assert not missing, f"brief is missing sections: {missing}"


def test_brief_respects_the_prompt_word_limit(brief):
    words = len(brief.split())
    assert words <= PROMPT_WORD_LIMIT, (
        f"brief is {words} words, over the {PROMPT_WORD_LIMIT}-word limit stated in "
        "prompts/production_prompt.md"
    )


def test_every_dollar_figure_traces_to_the_analysis(brief, computed_values):
    quoted = [float(m.replace(",", "")) for m in re.findall(r"\$([\d,]+\.?\d*)K?", brief)]
    assert quoted, "no dollar figures found in the brief"
    untraceable = [v for v in quoted if not _traces_to_analysis(v, computed_values)]
    assert not untraceable, f"dollar figures not present in analysis.json: {untraceable}"


def test_every_percentage_traces_to_the_analysis(brief, computed_values):
    quoted = [float(m) for m in re.findall(r"([\d]+\.?\d*)%", brief)]
    assert quoted, "no percentages found in the brief"
    untraceable = [v for v in quoted if not _traces_to_analysis(v, computed_values)]
    assert not untraceable, f"percentages not present in analysis.json: {untraceable}"


def test_at_least_three_ranked_reorder_recommendations(brief):
    ranked = re.findall(r"\*\*(\d)\. ", brief)
    assert len(ranked) >= 3, f"expected at least 3 ranked reorders, found {len(ranked)}"
    assert ranked == sorted(ranked), "reorder ranking is not in ascending order"


def test_phase_out_sku_is_not_in_the_reorder_ranking(brief, analysis):
    """Propolis is suppressed by business rule while cover stays above 30 days."""
    propolis = next(s for s in analysis["skus"] if s["sku"] == "Propolis Tincture 30ml")
    if propolis["reorder_candidate"]:
        pytest.skip("Propolis is an urgent phase-out reorder in this dataset")

    ranking = brief.split("## Reorder Priorities", 1)[1].split("## Watchlist", 1)[0]
    assert "Propolis" not in ranking, (
        "Propolis appears in the reorder ranking despite being suppressed by the "
        "phase-out rule"
    )
    assert "Propolis" in brief, "Propolis should still be flagged on the watchlist"


def test_brief_does_not_claim_profitability(brief):
    """The dataset has no cost data, so these words should only appear as a caveat."""
    forbidden = ["gross margin", "contribution margin", "profit margin", "CAC", "ROAS"]
    present = [term for term in forbidden if term.lower() in brief.lower()]
    assert not present, f"brief makes claims the data cannot support: {present}"
