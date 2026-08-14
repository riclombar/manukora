"""Deterministic metric calculation.

Same input, same output, every time. No forecasting, no estimation, no judgment.
Rounding happens only at the output boundary, never in intermediate arithmetic.
"""

from __future__ import annotations

from . import business_rules as rules

MONTHS = ["M1", "M2", "M3", "M4"]

#: The brief: M4 combined Shopify + Amazon is the current sell-through baseline.
CURRENT_MONTH = "M4"


def combined_demand_by_month(row: dict) -> dict[str, int]:
    """Shopify + Amazon units per month. Inventory is pooled, so demand is too."""
    return {
        month: row[f"Shopify_{month}"] + row[f"Amazon_{month}"] for month in MONTHS
    }


def revenue_opportunity(current_demand: int, retail_price: float) -> float:
    """Monthly revenue at list price.

    This is gross revenue, not margin or profit. The dataset contains no cost, fee,
    discount or return information, so no profitability claim can be made from it.
    """
    return current_demand * retail_price


def stock_cover(stock_on_hand: int, current_demand: int) -> tuple[float | None, float | None]:
    """Months and days of cover at the current sell-through rate.

    Returns (None, None) when current demand is zero. Cover is genuinely undefined
    in that case; representing it as infinite or as a large number would read as
    "well stocked" when the real situation is "we do not know". Callers must handle
    the None explicitly.
    """
    if current_demand == 0:
        return None, None
    months = stock_on_hand / current_demand
    return months, months * rules.DAYS_PER_MONTH


def trend(sku: str, combined: dict[str, int]) -> dict:
    """Percentage change in combined demand from the SKU's baseline month to M4."""
    baseline_month = rules.trend_baseline_month(sku)
    baseline_value = combined[baseline_month]
    current_value = combined[CURRENT_MONTH]

    if baseline_value == 0:
        return {
            "trend_baseline_month": baseline_month,
            "trend_percent": None,
            "trend_direction": "undefined",
        }

    percent = (current_value - baseline_value) / baseline_value * 100.0

    if abs(percent) <= rules.FLAT_TREND_THRESHOLD_PERCENT:
        direction = "flat"
    elif percent > 0:
        direction = "growing"
    else:
        direction = "declining"

    return {
        "trend_baseline_month": baseline_month,
        "trend_percent": percent,
        "trend_direction": direction,
    }


def incoming_order(row: dict, current_demand: int, stock_on_hand: int) -> dict:
    """Open purchase order state and its projected effect on inventory.

    Order_Arrival_Months = 0 means no order exists. It does not mean the order lands
    immediately, so the only reliable signal that an order exists is Units_On_Order.

    The projection assumes M4 demand holds flat until the order arrives. That is an
    assumption, not a forecast, and is labelled as such in the output. Current cover
    and post-arrival cover are reported separately and never merged.
    """
    units_on_order = row["Units_On_Order"]
    arrival_months = row["Order_Arrival_Months"]
    has_incoming = units_on_order > 0

    result = {
        "units_on_order": units_on_order,
        "order_arrival_months": arrival_months,
        "has_incoming_order": has_incoming,
        "demand_before_arrival": None,
        "projected_stock_at_arrival": None,
        "projected_cover_after_arrival_months": None,
        "stockout_before_arrival": None,
    }

    if not has_incoming or current_demand == 0:
        return result

    demand_before_arrival = current_demand * arrival_months
    projected_stock = stock_on_hand - demand_before_arrival + units_on_order

    result["demand_before_arrival"] = demand_before_arrival
    result["projected_stock_at_arrival"] = projected_stock
    result["projected_cover_after_arrival_months"] = projected_stock / current_demand
    # True when consumption outruns stock before the shipment lands.
    result["stockout_before_arrival"] = (stock_on_hand - demand_before_arrival) < 0
    return result


def analyse_sku(row: dict) -> dict:
    """Full deterministic metric set plus business-rule flags for one SKU."""
    sku = row["SKU"]
    combined = combined_demand_by_month(row)
    current_demand = combined[CURRENT_MONTH]
    stock_on_hand = row["Stock_On_Hand"]

    cover_months, cover_days = stock_cover(stock_on_hand, current_demand)
    target = rules.effective_target_months_cover(sku, row["Target_Months_Cover"])

    result = {
        "sku": sku,
        "combined_demand_by_month": combined,
        "current_monthly_demand": current_demand,
        "retail_price_usd": row["Retail_Price_USD"],
        "revenue_opportunity_usd": revenue_opportunity(
            current_demand, row["Retail_Price_USD"]
        ),
        "stock_on_hand": stock_on_hand,
        "stock_cover_months": cover_months,
        "stock_cover_days": cover_days,
        "target_months_cover": target,
        # "business_rule" whenever a Manukora rule governs this SKU's target, even if the
        # extract happens to carry the same value. Otherwise the source field would
        # contradict rules_applied.
        "target_months_cover_source": (
            "business_rule" if sku in rules.EXTENDED_COVER_TARGETS else "source_data"
        ),
    }
    result.update(trend(sku, combined))
    result.update(incoming_order(row, current_demand, stock_on_hand))
    result.update(
        rules.apply_reorder_rules(
            sku,
            stock_cover_months=cover_months,
            stock_cover_days=cover_days,
            target_months_cover=target,
        )
    )
    return result
