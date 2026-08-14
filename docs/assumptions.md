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

- Shopify and Amazon units are pooled into a single combined demand figure at load time and
  are not reported separately, because inventory is pooled and every reorder decision is
  made on the combined number. If channel-level divergence ever needs to drive a decision,
  the per-channel columns are still in the source CSV and would have to be surfaced.

**Output discipline**

- Every number in the brief must trace to a deterministic calculation in code.
- Recommendations must distinguish confirmed facts (computed from data) from interpretation
  (judgment about what to do). The brief should make that separation visible to the reader.
- Missing commercial metrics are never fabricated or estimated. Where a decision depends on
  data we do not have, the brief says so.

**Introduced while implementing the deterministic layer**

- **Days per month = 30 (flat).** Manukora's Propolis rule is expressed in days while every
  other input is in months. We convert at a flat 30 days per month so the two are
  comparable. Calendar months differ, so a SKU sitting within a day or two of the 30-day
  threshold should be reviewed by a human rather than trusted to the flag.
- **Flat-trend band of ±2%.** Manukora did not define when a demand change stops being
  noise. Anything within ±2% from baseline to M4 is labelled `flat`; outside it, `growing`
  or `declining`. No SKU in the current dataset is near this boundary, so the choice does
  not affect present output.
- **Zero demand leaves cover undefined.** If M4 demand is zero, `stock_cover_months` is
  `null` and the SKU is marked `needs_manual_review` rather than shown as infinite cover.
  Infinite cover reads as "well stocked" when the real situation is "we do not know."
- **MGO 1700+ target is enforced in code, not read from the extract.** The 3-month target is
  applied regardless of what `Target_Months_Cover` contains, so the rule survives a future
  extract that carries the standard 2-month default. The output records whether the target
  came from the source data or from the rule.
- **Stock cover excludes units on order.** Current cover measures stock on hand only.
  Post-arrival cover is reported as a separate projected field and the two are never merged.
- **Projected post-arrival inventory assumes flat demand.** `projected_stock_at_arrival`
  assumes M4 demand holds until the shipment lands. This is an arithmetic projection, not a
  forecast, and is labelled as such in the output. Where consumption outruns stock before
  arrival, `stockout_before_arrival` is set rather than the projection being silently
  clipped at zero.
- **No priority score.** Reorder *eligibility* is deterministic and lives in code. Reorder
  *priority* is not computed, because ranking revenue at stake against trend and cover is
  business judgment. Encoding it as a weighted formula would hide that judgment behind a
  number nobody can audit.
- **Validation reports all failures at once.** The loader collects every problem in the file
  before raising, so a data owner can fix the extract in one pass rather than one error at
  a time.
- **No runtime dependencies.** The pipeline uses only the standard library. At 12 SKUs a
  dataframe adds a dependency without adding capability.

**Introduced while adding the AI briefing layer**

- **The model receives `analysis.json`, never the CSV.** Raw source data would let the model
  recompute metrics and disagree with the deterministic layer. The payload is further
  reduced to the fields needed for the decision.
- **Temperature is fixed at 0.** An executive brief that changes wording run to run
  undermines trust in the pipeline. This is a reporting task, not a creative one.
- **Generation failures are hard failures.** An empty response, a missing required section,
  a brief under 200 words, or one over 1,000 words all abort without writing a file. A
  partial or bloated brief presented as complete is worse than no brief.
- **`analysis.json` is never modified by the AI layer.** If generation fails, the
  deterministic analysis remains intact and independently inspectable.
- **Length limits are our numbers, not Manukora's.** The brief must be readable in about
  five minutes. The prompt sets a hard limit of 900 words (target 750–850), the code fails
  above 1,000, and `tests/test_brief_consistency.py` asserts the stricter 900.
- **Default model is `claude-sonnet-5`**, overridable via `ANTHROPIC_MODEL` or `--model`.
  Model choice is an operational decision, not a business rule.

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
  We treat cover below target as at risk, and implement no second urgency tier — the only
  day-based threshold in the code is Manukora's 30-day Propolis rule. If the business wants
  an "urgent" band, it needs to define one.
- **Propolis end date.** "Q2 2026" is a quarter, not a date. Whether stock needs to last to
  1 April or 30 June changes whether the SKU is actually at risk.
