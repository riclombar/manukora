"""Tests for the deterministic analysis layer.

These target the calculations and rules a wrong answer would actually cost money on,
rather than aiming for coverage. Expected values are computed by hand from the
supplied mock data and stated in the test so a reviewer can check them without
running anything.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from src import business_rules as rules
from src import metrics
from src.main import SOURCE_CSV, build_analysis
from src.validation import DataValidationError, load_and_validate

TOLERANCE = 1e-6


@pytest.fixture(scope="module")
def rows_by_sku() -> dict[str, dict]:
    return {row["SKU"]: row for row in load_and_validate(SOURCE_CSV)}


@pytest.fixture(scope="module")
def analysis_by_sku() -> dict[str, dict]:
    return {sku["sku"]: sku for sku in build_analysis()["skus"]}


# --- Demand, revenue and cover -------------------------------------------------


def test_m4_demand_is_pooled_shopify_plus_amazon(analysis_by_sku):
    # MGO 514+ 500g: Shopify 228 + Amazon 164 = 392
    assert analysis_by_sku["Manuka Honey MGO 514+ 500g"]["current_monthly_demand"] == 392


def test_revenue_opportunity_uses_list_price(analysis_by_sku):
    # 392 units * $79.99 = $31,356.08
    sku = analysis_by_sku["Manuka Honey MGO 514+ 500g"]
    assert sku["revenue_opportunity_usd"] == pytest.approx(31356.08, abs=0.01)


def test_stock_cover_months_and_days(analysis_by_sku):
    # 780 on hand / 392 per month = 1.9898 months = 59.69 days
    sku = analysis_by_sku["Manuka Honey MGO 514+ 500g"]
    assert sku["stock_cover_months"] == pytest.approx(1.99, abs=0.01)
    assert sku["stock_cover_days"] == pytest.approx(59.69, abs=0.01)


@pytest.mark.parametrize(
    "sku_name,demand,cover_months,revenue",
    [
        ("Manuka Honey MGO 514+ 500g", 392, 1.99, 31356.08),
        ("Manuka Honey MGO 850+ 500g", 244, 1.80, 26837.56),
        ("Bioactive Blend Energy 250g", 388, 1.91, 15516.12),
        ("Bioactive Blend Recovery 250g", 364, 1.68, 14556.36),
        ("Propolis Tincture 30ml", 168, 1.37, 5878.32),
        ("Manuka Honey MGO 1700+ 100g", 300, 2.80, 17997.00),
    ],
)
def test_manual_verification_table(analysis_by_sku, sku_name, demand, cover_months, revenue):
    """Sanity checks computed by hand against the mock data."""
    sku = analysis_by_sku[sku_name]
    assert sku["current_monthly_demand"] == demand
    assert sku["stock_cover_months"] == pytest.approx(cover_months, abs=0.01)
    assert sku["revenue_opportunity_usd"] == pytest.approx(revenue, abs=0.01)


def test_zero_demand_leaves_cover_undefined_rather_than_infinite(rows_by_sku):
    row = dict(rows_by_sku["Manuka Honey MGO 850+ 500g"])
    row["Shopify_M4"] = 0
    row["Amazon_M4"] = 0

    result = metrics.analyse_sku(row)

    assert result["current_monthly_demand"] == 0
    assert result["stock_cover_months"] is None
    assert result["stock_cover_days"] is None
    assert result["below_target_cover"] is None
    assert result["reorder_candidate"] is False
    assert result["needs_manual_review"] is True


# --- Trend ---------------------------------------------------------------------


def test_bioactive_trend_uses_m2_not_m1(analysis_by_sku):
    # Energy: M1 272, M2 308, M4 388. From M2: (388-308)/308 = +25.97%.
    # From M1 it would have been +42.65%, which would overstate the growth.
    sku = analysis_by_sku["Bioactive Blend Energy 250g"]
    assert sku["trend_baseline_month"] == "M2"
    assert sku["trend_percent"] == pytest.approx(25.97, abs=0.01)
    assert sku["trend_direction"] == "growing"


def test_standard_sku_trend_uses_m1(analysis_by_sku):
    # MGO 100+ 250g: M1 924, M4 1032 -> +11.69%
    sku = analysis_by_sku["Manuka Honey MGO 100+ 250g"]
    assert sku["trend_baseline_month"] == "M1"
    assert sku["trend_percent"] == pytest.approx(11.69, abs=0.01)
    assert sku["trend_direction"] == "growing"


def test_trend_direction_labels_respect_flat_threshold(rows_by_sku):
    row = dict(rows_by_sku["Manuka Honey MGO 100+ 250g"])
    # M1 combined = 924; set M4 to 933 -> +0.97%, inside the +/-2% flat band.
    row["Shopify_M4"], row["Amazon_M4"] = 933, 0
    assert metrics.analyse_sku(row)["trend_direction"] == "flat"

    # Set M4 to 800 -> -13.4%, clearly declining.
    row["Shopify_M4"], row["Amazon_M4"] = 800, 0
    assert metrics.analyse_sku(row)["trend_direction"] == "declining"


# --- Business rules ------------------------------------------------------------


def test_mgo_1700_uses_three_month_target(analysis_by_sku):
    sku = analysis_by_sku["Manuka Honey MGO 1700+ 100g"]
    assert sku["target_months_cover"] == 3.0
    # 2.8 months of cover against a 3-month target is below target.
    assert sku["below_target_cover"] is True


def test_mgo_1700_target_survives_a_wrong_source_value(rows_by_sku):
    """The 3-month rule must hold even if a future extract carries the 2-month default."""
    row = dict(rows_by_sku["Manuka Honey MGO 1700+ 100g"])
    row["Target_Months_Cover"] = 2.0
    result = metrics.analyse_sku(row)
    assert result["target_months_cover"] == 3.0
    assert result["target_months_cover_source"] == "business_rule"


def test_propolis_is_flagged_but_not_a_normal_reorder_candidate(analysis_by_sku):
    # 230 on hand / 168 per month = 1.37 months = 41.07 days.
    # Below the 2-month target, but above the 30-day phase-out threshold.
    sku = analysis_by_sku["Propolis Tincture 30ml"]
    assert sku["stock_cover_days"] == pytest.approx(41.07, abs=0.01)
    assert sku["is_phase_out"] is True
    assert sku["below_target_cover"] is True
    assert sku["phase_out_risk"] is True
    assert sku["reorder_candidate"] is False
    assert sku["reorder_suppressed_by_rule"] is True
    assert sku["phase_out_urgent_reorder"] is False


def test_propolis_becomes_urgent_below_thirty_days(rows_by_sku):
    row = dict(rows_by_sku["Propolis Tincture 30ml"])
    row["Stock_On_Hand"] = 140  # 140 / 168 = 0.833 months = 25 days
    result = metrics.analyse_sku(row)
    assert result["stock_cover_days"] == pytest.approx(25.0, abs=0.01)
    assert result["phase_out_urgent_reorder"] is True
    assert result["reorder_candidate"] is True
    assert result["reorder_suppressed_by_rule"] is False


# --- Order state ---------------------------------------------------------------


def test_zero_arrival_months_is_not_treated_as_immediate_arrival(analysis_by_sku):
    sku = analysis_by_sku["Manuka Honey MGO 263+ 500g"]
    assert sku["units_on_order"] == 0
    assert sku["order_arrival_months"] == 0
    assert sku["has_incoming_order"] is False
    assert sku["projected_stock_at_arrival"] is None


def test_incoming_order_projection(analysis_by_sku):
    # MGO 514+ 250g: demand 940, stock 3400, 1600 units arriving in 1 month.
    # Demand before arrival 940; projected stock 3400 - 940 + 1600 = 4060.
    sku = analysis_by_sku["Manuka Honey MGO 514+ 250g"]
    assert sku["has_incoming_order"] is True
    assert sku["demand_before_arrival"] == 940
    assert sku["projected_stock_at_arrival"] == 4060
    assert sku["projected_cover_after_arrival_months"] == pytest.approx(4.32, abs=0.01)
    assert sku["stockout_before_arrival"] is False


# --- Validation ----------------------------------------------------------------


def _write_csv(tmp_path: Path, rows: list[dict], fieldnames: list[str]) -> Path:
    path = tmp_path / "data.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path


@pytest.fixture
def source_rows() -> list[dict]:
    with SOURCE_CSV.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


@pytest.fixture
def source_fields() -> list[str]:
    with SOURCE_CSV.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle).fieldnames)


def test_duplicate_sku_fails_validation(tmp_path, source_rows, source_fields):
    rows = source_rows + [source_rows[0]]
    with pytest.raises(DataValidationError, match="duplicate SKU"):
        load_and_validate(_write_csv(tmp_path, rows, source_fields))


def test_negative_stock_fails_validation(tmp_path, source_rows, source_fields):
    rows = [dict(row) for row in source_rows]
    rows[0]["Stock_On_Hand"] = "-50"
    with pytest.raises(DataValidationError, match="Stock_On_Hand"):
        load_and_validate(_write_csv(tmp_path, rows, source_fields))


def test_missing_required_column_fails_validation(tmp_path, source_rows, source_fields):
    fields = [f for f in source_fields if f != "Retail_Price_USD"]
    rows = [{k: v for k, v in row.items() if k != "Retail_Price_USD"} for row in source_rows]
    with pytest.raises(DataValidationError, match="Retail_Price_USD"):
        load_and_validate(_write_csv(tmp_path, rows, fields))


def test_zero_retail_price_fails_validation(tmp_path, source_rows, source_fields):
    rows = [dict(row) for row in source_rows]
    rows[0]["Retail_Price_USD"] = "0"
    with pytest.raises(DataValidationError, match="Retail_Price_USD"):
        load_and_validate(_write_csv(tmp_path, rows, source_fields))


def test_missing_value_fails_validation(tmp_path, source_rows, source_fields):
    rows = [dict(row) for row in source_rows]
    rows[0]["Shopify_M4"] = ""
    with pytest.raises(DataValidationError, match="Shopify_M4"):
        load_and_validate(_write_csv(tmp_path, rows, source_fields))


def test_validation_reports_every_problem_at_once(tmp_path, source_rows, source_fields):
    rows = [dict(row) for row in source_rows]
    rows[0]["Stock_On_Hand"] = "-1"
    rows[1]["Retail_Price_USD"] = "0"
    with pytest.raises(DataValidationError) as excinfo:
        load_and_validate(_write_csv(tmp_path, rows, source_fields))
    message = str(excinfo.value)
    assert "Stock_On_Hand" in message and "Retail_Price_USD" in message


# --- Source data integrity -----------------------------------------------------


def test_source_data_loads_cleanly(rows_by_sku):
    assert len(rows_by_sku) == 12
    assert rules.DAYS_PER_MONTH == 30.0
