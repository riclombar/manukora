# Assumptions

This file separates what Manukora explicitly told us from what we decided ourselves.
Anything in the second section is a choice that could reasonably have been made differently
and should be reviewed.

## 1. Rules provided by Manukora

These come directly from the practical brief. They are not assumptions.

- M1 = December 2025. M4 = March 2026, the most recent month.
- M4 combined Shopify + Amazon units is the current sell-through baseline.
- Shopify and Amazon draw from a single pooled inventory position.
- Bioactive Blends launched mid-January 2026; trend is assessed M2 → M4, not against M1.
- Propolis Tincture 30ml is being phased out in Q2 2026. Stockout risk should be flagged,
  but reorder is deprioritized unless cover drops below 30 days.
- MGO 1700+ 100g has a target cover of 3 months instead of 2, due to premium price point
  and longer supplier lead times.
- `Order_Arrival_Months = 0` means no order is currently placed — not that it arrives now.
- `Units_On_Order` is the quantity in the next confirmed shipment.
- `Target_Months_Cover` is the desired inventory buffer in months.
- `Retail_Price_USD` is current list price.
- Revenue opportunity = retail price × projected monthly demand.
- Reorder priority should generally follow revenue at stake, but tension between high
  revenue and declining demand must be flagged rather than silently optimized.

## 2. Implementation assumptions

Choices we are making to build the system. Each is reversible.

**Demand baseline**

- Current stock cover is computed against M4 combined demand, per the brief.
- "Projected monthly demand" for revenue opportunity also starts from M4 combined demand.
  Whether it should instead be trend-adjusted is an open question — see §3.

**Inventory representation**

- Stock on hand and incoming inventory are reported separately, not merged into one number.
  An executive should be able to see current cover and cover-after-arrival distinctly,
  because they imply different actions.
- Cover is expressed in months and converted to days as `months × 30` where a day-based
  threshold is required (the Propolis 30-day rule).

**Revenue**

- Revenue opportunity uses list price. It is a gross revenue figure, not profit, and the
  output must label it that way. No margin, fee, discount, or return data exists in the
  dataset, so no profitability claim can be made.

**Channel**

- Channel splits are reported for context, but reorder decisions are made on pooled demand,
  since inventory is pooled.

**Output discipline**

- Every number in the brief must trace to a deterministic calculation in code.
- Recommendations must distinguish confirmed facts (computed from data) from interpretation
  (judgment about what to do). The brief should make that separation visible to the reader.
- Missing commercial metrics are never fabricated or estimated. Where a decision depends on
  data we do not have, the brief says so.

## 3. Open questions to validate

Marked explicitly rather than answered by guessing.

- **Projection basis.** Should projected monthly demand be M4 as-is, or a trend-extrapolated
  figure? M4 is simpler and defensible; trend-adjusted is more realistic for fast-growing
  SKUs like the Bioactive Blends. This materially changes the revenue ranking.
- **Reorder quantity.** The brief asks for reorder *recommendations* but does not define how
  to size an order. A reasonable default is `target cover × projected demand − (stock on hand
  + units on order)`, but supplier MOQs, case packs, and lead times are unknown.
- **Lead time.** `Order_Arrival_Months` tells us when an existing order lands, but not how
  long a *new* order would take. Without that, "when to reorder" can only be expressed as
  urgency, not as a specific date.
- **Risk threshold.** No explicit definition of "at risk" was given beyond the target cover.
  We will treat cover below target as at risk and cover below roughly one month as urgent,
  and label that as our definition rather than Manukora's.
- **Propolis end date.** "Q2 2026" is a quarter, not a date. Whether stock needs to last to
  1 April or 30 June changes whether the SKU is actually at risk.
