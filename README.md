# Manukora S&OP AI Automation

## Overview

Manukora sells New Zealand honey and wellness products into the US through Shopify, Amazon,
and retail. Each month the team runs an S&OP review: sales, stock levels, demand signals,
and reorder decisions. Today most of that work is manual — data is pulled into spreadsheets
and someone has to turn it into a meeting narrative.

This repository builds a system that converts monthly sales and inventory data into a
concise executive briefing that can be read in about five minutes and acted on.

The goal is **decision support, not spreadsheet summarization**. A summary restates what the
data already says. This system is meant to turn the data into a ranked set of decisions,
with the business reasoning behind each one made explicit.

## Business Questions

The briefing exists to answer:

- What changed since last month?
- What is selling well and what is selling poorly?
- Where is inventory at risk?
- Which SKUs require a reorder decision?
- How much revenue opportunity is attached to those decisions?
- What deserves executive attention, and in what order?

## Proposed System

```
Source data
    ↓
Data validation
    ↓
Deterministic calculations
    ↓
Business rules
    ↓
Structured analysis
    ↓
LLM synthesis
    ↓
Executive S&OP Brief
```

- **Source data** — the monthly CSV extract of unit sales by channel, inventory position,
  open orders, target cover, and list price.
- **Data validation** — schema, types, required columns, non-negative values, and
  no missing SKUs. The pipeline should fail loudly rather than produce a confident brief
  from broken input.
- **Deterministic calculations** — demand baselines, trend, stock cover, cover including
  incoming orders, reorder gaps, and revenue opportunity. All in code, all testable.
- **Business rules** — the exceptions Manukora has specified (Bioactive trend window,
  Propolis phase-out, MGO 1700+ cover target, meaning of `Order_Arrival_Months = 0`).
- **Structured analysis** — a machine-readable object per SKU: computed metrics, flags,
  and a priority ranking. This is the only thing the LLM is allowed to reason over.
- **LLM synthesis** — narrative, prioritization explanation, and handling of competing
  signals (e.g. high revenue at stake but declining demand).
- **Executive S&OP Brief** — the final short-form output.

## AI Boundaries

**Code owns the numbers. The LLM owns the narrative.**

Python is responsible for every deterministic calculation and every explicit business rule:

- M4 demand = Shopify M4 + Amazon M4
- stock cover = stock on hand / M4 demand
- revenue opportunity = projected monthly demand × retail price
- trend windows, including the Bioactive Blend M2 start
- the MGO 1700+ 3-month target cover
- Propolis reorder deprioritization
- interpretation of `Order_Arrival_Months = 0`

The LLM is responsible for:

- synthesizing the computed analysis into an executive narrative
- explaining competing or contradictory signals
- articulating why one priority sits above another
- writing for a non-technical reader

The LLM must not invent, recalculate, or override core financial or inventory metrics.
It receives pre-computed values and reasons about them. If a number does not appear in the
structured analysis it is passed, it does not belong in the brief.

## Business Rules

Provided by Manukora:

- M1 = December 2025; M4 = March 2026 (most recent month).
- M4 combined Shopify + Amazon demand is the current sell-through baseline.
- All Shopify and Amazon orders draw from a single pooled inventory position.
- Bioactive Blends launched mid-January 2026 — assess trend from M2 to M4, not against M1.
- Propolis Tincture 30ml is being phased out in Q2 2026. Flag stockout risk before then,
  but deprioritize reorder unless cover drops below 30 days.
- MGO 1700+ 100g has a 3-month target cover (premium price point, longer supplier lead time).
  All other SKUs use their stated target.
- `Order_Arrival_Months = 0` means no order is currently placed. It does not mean the order
  arrives immediately.
- Revenue opportunity = retail price × projected monthly demand.
- Where two SKUs both need reordering, more revenue at stake usually means higher priority —
  but a high-revenue SKU with clearly declining demand should have that tension flagged
  rather than optimized blindly.

## What This Data Can and Cannot Tell Us

### What we can determine

From the supplied dataset — unit sales by SKU and channel across four months, stock on hand,
units on order, order arrival timing, target cover, and retail price — we can determine:

- demand level and direction by SKU and by channel
- current stock cover and cover including confirmed incoming inventory
- which SKUs are at risk of stocking out, and roughly when
- which SKUs have no open purchase order
- approximate monthly revenue at stake per SKU, at list price
- a defensible reorder priority ranking

That is enough to run a credible monthly S&OP conversation.

### What we cannot determine confidently

It is not enough to decide where Manukora should put its next incremental growth dollar.
The dataset has no view of:

- **Product economics** — gross or contribution margin by SKU, channel fees, returns and
  refunds, discount and promotion history.
- **Acquisition economics** — customer acquisition cost, advertising spend by product and
  channel, product-level marketing efficiency.
- **Demand quality** — traffic, conversion rate, repeat purchase and retention, cohort
  behaviour, customer segmentation, acquisition source.
- **Supply reliability** — actual supplier lead-time variability and historical stockouts,
  which determine how much buffer a target cover really needs.

### Why this matters

**Revenue opportunity is not the same as economic opportunity.**

Two SKUs can carry similar monthly revenue at list price and still be very different
decisions. One may have twice the margin. One may only sell with paid acquisition behind it.
One may drive repeat purchase while the other is a one-time buy. Revenue at list price says
nothing about any of that.

So the current dataset can surface real commercial signals and generate credible hypotheses.
It cannot, on its own, tell the business where to allocate incremental growth investment.
The briefing should be explicit about that boundary rather than implying more certainty
than the data supports.

## How This Could Connect to Growth

A useful growth process connects:

```
business objective
    → reliable measurement
    → identification of bottlenecks and opportunities
    → hypotheses
    → prioritization
    → experiment or intervention
    → measurement of commercial impact
    → scale, iterate, or stop
```

The S&OP system already produces the measurement layer for one part of the business:
demand and inventory. Adding the commercial datasets listed above would let the same
pipeline move from *"which SKU do we reorder"* toward *"which SKU do we invest behind, and
what would we expect to happen."* That is a natural extension, not the current scope, and
this repository does not attempt it.

## Running the Deterministic Analysis Layer

The validation, metric, and business-rule layers are implemented. No LLM is involved at
this stage — the output is the trusted structured input the synthesis layer will later
reason over.

Requires Python 3.10+. The pipeline itself has no runtime dependencies beyond the standard
library; `pytest` is only needed to run the tests.

```bash
pip install -r requirements.txt   # dev only: installs pytest
python -m src.main                # or: python src/main.py
pytest                            # run the test suite
```

`python -m src.main` reads `data/mockup_data.csv`, validates it, computes metrics, applies
the business rules, and writes **`output/analysis.json`**. If validation fails the script
prints every problem it found and exits non-zero without producing an output file.

Each SKU record in `analysis.json` carries its computed metrics, its rule flags, and a
`rules_applied` list, so any figure can be traced back through *source data → calculation →
business rule*.

## Repository Structure

```
README.md                  Business problem, system design, AI boundaries, data limits
requirements.txt           Dev dependency (pytest); the pipeline itself is stdlib-only
data/mockup_data.csv       Supplied mock dataset, unmodified
docs/assumptions.md        Rules given by Manukora vs. assumptions made during implementation
prompts/initial_prompt.md  The exploratory prompt used to frame the problem before building
src/validation.py          Schema, type and business-range checks; fails loudly
src/metrics.py             Demand, revenue opportunity, stock cover, trend, order state
src/business_rules.py      Manukora's explicit rules and exceptions, isolated for review
src/main.py                Pipeline entry point; writes output/analysis.json
tests/test_analysis.py     Tests for the calculations and rules that carry business risk
output/analysis.json       Generated structured analysis
```

The LLM synthesis layer, the production prompt, and the generated executive briefing will be
added in subsequent commits.

## Current Status

The deterministic layer is complete and tested: the pipeline validates the extract, computes
every metric in code, applies Manukora's stated business rules and exceptions, and emits a
structured analysis.

It deliberately stops short of ranking SKUs. Reorder *eligibility* is deterministic and lives
in code; reorder *priority* — weighing revenue at stake against trend, cover, and open orders
— is business judgment and is left to the synthesis layer, so the reasoning stays visible to
the reader instead of being hidden inside an arbitrary score.
