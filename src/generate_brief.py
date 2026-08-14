"""Generate the executive S&OP briefing from the deterministic analysis.

    python -m src.generate_brief            # calls the Anthropic API, writes the brief
    python -m src.generate_brief --dry-run  # prints the exact payload, no API call

Reads output/analysis.json, builds a compact structured payload, sends it to Claude with
the production prompt, and writes output/march_2026_sop_brief.md.

This module never recalculates a metric and never modifies analysis.json. If the model
call fails, the deterministic analysis is left untouched and independently inspectable.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src import llm_client
    from src.llm_client import LLMError
else:
    from . import llm_client
    from .llm_client import LLMError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ANALYSIS_JSON = PROJECT_ROOT / "output" / "analysis.json"
PRODUCTION_PROMPT = PROJECT_ROOT / "prompts" / "production_prompt.md"
BRIEF_OUTPUT = PROJECT_ROOT / "output" / "march_2026_sop_brief.md"

#: Sent to the model. Everything else in analysis.json is either redundant or not needed
#: for the decision, and a smaller payload is easier to audit.
PAYLOAD_FIELDS = [
    "sku",
    "combined_demand_by_month",
    "current_monthly_demand",
    "retail_price_usd",
    "revenue_opportunity_usd",
    "stock_on_hand",
    "stock_cover_months",
    "stock_cover_days",
    "target_months_cover",
    "trend_baseline_month",
    "trend_percent",
    "trend_direction",
    "units_on_order",
    "order_arrival_months",
    "has_incoming_order",
    "projected_stock_at_arrival",
    "projected_cover_after_arrival_months",
    "below_target_cover",
    "reorder_candidate",
    "is_phase_out",
    "phase_out_risk",
    "phase_out_urgent_reorder",
    "rules_applied",
]

REQUIRED_TOP_LEVEL = ["analysis_period", "skus"]

#: The generated brief must contain these headings. A response missing them means the
#: model drifted from the format and the output should not be presented as a brief.
REQUIRED_SECTIONS = [
    "## Executive Summary",
    "## Sales & Demand",
    "## Inventory Risks",
    "## Reorder Priorities",
    "## Watchlist",
    "## Decisions / Actions",
]


class BriefGenerationError(Exception):
    """Raised when the briefing cannot be produced."""


def load_analysis(path: Path = ANALYSIS_JSON) -> dict:
    if not path.exists():
        raise BriefGenerationError(
            f"{path.relative_to(PROJECT_ROOT)} not found.\n"
            "  Run the deterministic analysis first:  python -m src.main"
        )
    try:
        analysis = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise BriefGenerationError(
            f"{path.relative_to(PROJECT_ROOT)} is not valid JSON ({error}).\n"
            "  Regenerate it with:  python -m src.main"
        ) from None

    if not isinstance(analysis, dict):
        raise BriefGenerationError("analysis.json must contain a JSON object.")

    missing = [key for key in REQUIRED_TOP_LEVEL if key not in analysis]
    if missing:
        raise BriefGenerationError(
            "analysis.json is missing required key(s): " + ", ".join(missing)
        )
    if not analysis["skus"]:
        raise BriefGenerationError("analysis.json contains no SKUs.")

    return analysis


def build_payload(analysis: dict) -> dict:
    """Reduce the analysis to the fields the model needs to make a decision."""
    return {
        "analysis_period": analysis["analysis_period"],
        "period_labels": analysis.get("period_labels", {}),
        "demand_baseline": analysis.get("demand_baseline"),
        "data_notes": analysis.get("notes", []),
        "metrics_status": (
            "All figures below were calculated in Python from validated source data and "
            "all business rules have already been applied. Do not recalculate them."
        ),
        "skus": [
            {field: sku[field] for field in PAYLOAD_FIELDS if field in sku}
            for sku in analysis["skus"]
        ],
    }


def load_prompt(path: Path = PRODUCTION_PROMPT) -> str:
    if not path.exists():
        raise BriefGenerationError(
            f"Production prompt not found at {path.relative_to(PROJECT_ROOT)}."
        )
    text = path.read_text(encoding="utf-8")
    # Everything after the first horizontal rule is the prompt itself; the header above
    # it documents the file for human readers.
    marker = "\n---\n"
    return text.split(marker, 1)[1].strip() if marker in text else text.strip()


#: Length guardrails. Too short means the model failed; too long means it drifted into a
#: report the executive will not finish, which is the failure mode this brief exists to
#: avoid. Both are treated as generation failures rather than written out silently.
MIN_WORDS = 200
MAX_WORDS = 1000


def validate_brief(brief: str) -> None:
    words = len(brief.split())
    if words < MIN_WORDS:
        raise BriefGenerationError(
            f"Model returned only {words} words — too short to be a usable brief. "
            "Nothing was written."
        )
    if words > MAX_WORDS:
        raise BriefGenerationError(
            f"Model returned {words} words, over the {MAX_WORDS}-word ceiling for a "
            "five-minute read. Nothing was written. Tighten the length instruction in "
            "prompts/production_prompt.md and retry."
        )
    missing = [section for section in REQUIRED_SECTIONS if section not in brief]
    if missing:
        raise BriefGenerationError(
            "Generated brief is missing required section(s): "
            + ", ".join(missing)
            + "\n  Nothing was written. Review prompts/production_prompt.md and retry."
        )


def write_brief(brief: str, path: Path = BRIEF_OUTPUT) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(brief.rstrip() + "\n", encoding="utf-8")
    except OSError as error:
        raise BriefGenerationError(f"Could not write {path}: {error}") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="print the payload that would be sent to the model, without calling the API",
    )
    parser.add_argument("--model", default=None, help="override the model id")
    args = parser.parse_args(argv)

    try:
        llm_client.load_dotenv(PROJECT_ROOT / ".env")
        analysis = load_analysis()
        payload = build_payload(analysis)

        if args.dry_run:
            print(json.dumps(payload, indent=2))
            return 0

        brief = llm_client.generate(
            load_prompt(),
            json.dumps(payload, indent=2),
            model=args.model,
        )
        validate_brief(brief)
        write_brief(brief)
    except (BriefGenerationError, LLMError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        print("output/analysis.json is unchanged.", file=sys.stderr)
        return 1

    print(f"Wrote {BRIEF_OUTPUT.relative_to(PROJECT_ROOT)} ({len(brief.split())} words)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
