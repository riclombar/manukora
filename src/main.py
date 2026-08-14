"""Entry point for the deterministic analysis layer.

    python -m src.main

Loads the source extract, validates it, computes metrics, applies business rules,
and writes output/analysis.json. No LLM is involved: this stage produces the trusted
structured input that the later synthesis layer will reason over.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__ in (None, ""):  # allow `python src/main.py` as well as `python -m src.main`
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src import metrics
    from src.validation import DataValidationError, load_and_validate
else:
    from . import metrics
    from .validation import DataValidationError, load_and_validate

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_CSV = PROJECT_ROOT / "data" / "mockup_data.csv"
OUTPUT_JSON = PROJECT_ROOT / "output" / "analysis.json"

ANALYSIS_PERIOD = "March 2026"  # M4, per the brief
PERIOD_LABELS = {
    "M1": "December 2025",
    "M2": "January 2026",
    "M3": "February 2026",
    "M4": "March 2026",
}

#: Fields rounded for readability at the output boundary only.
ROUNDING = {
    "revenue_opportunity_usd": 2,
    "stock_cover_months": 2,
    "stock_cover_days": 2,
    "trend_percent": 2,
    "projected_cover_after_arrival_months": 2,
}


def build_analysis(csv_path: Path = SOURCE_CSV) -> dict:
    rows = load_and_validate(csv_path)
    skus = [_round_for_output(metrics.analyse_sku(row)) for row in rows]
    return {
        "analysis_period": ANALYSIS_PERIOD,
        "period_labels": PERIOD_LABELS,
        "source": csv_path.name,
        "demand_baseline": "M4 combined Shopify + Amazon units",
        "notes": [
            "revenue_opportunity_usd is gross revenue at list price, not margin or profit",
            "stock_cover_* reflect stock on hand only and exclude units on order",
            "projected_* fields assume M4 demand holds flat until the order arrives",
            "null stock cover means current demand is zero and cover is undefined",
        ],
        "sku_count": len(skus),
        "skus": skus,
    }


def _round_for_output(record: dict) -> dict:
    for field, places in ROUNDING.items():
        value = record.get(field)
        if isinstance(value, float):
            record[field] = round(value, places)
    return record


def main() -> int:
    try:
        analysis = build_analysis()
    except DataValidationError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(
        json.dumps(analysis, indent=2) + "\n", encoding="utf-8"
    )

    candidates = [s for s in analysis["skus"] if s["reorder_candidate"]]
    print(f"Analysed {analysis['sku_count']} SKUs for {analysis['analysis_period']}.")
    print(f"Reorder candidates under current business rules: {len(candidates)}")
    print(f"Wrote {OUTPUT_JSON.relative_to(PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
