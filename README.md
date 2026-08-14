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
- **Structured analysis** — a machine-readable object per SKU: computed metrics and
  business-rule flags, used by the LLM to produce an explainable priority ranking. This is
  the only thing the LLM is allowed to reason over.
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

- demand level and direction by SKU (the system pools channels, since inventory is pooled)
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

## Setup and Run

Requires Python 3.10+. The pipeline has no runtime dependencies beyond the standard
library; `pytest` is only needed for the tests.

```bash
pip install -r requirements.txt        # dev only: installs pytest

cp .env.example .env                   # then add your Anthropic API key
# or: export ANTHROPIC_API_KEY=sk-ant-...

python -m src.main                     # -> output/analysis.json   (no LLM, no key needed)
python -m src.generate_brief           # -> output/march_2026_sop_brief.md
pytest                                 # run the test suite
```

The two stages are deliberately separate so the deterministic analysis stays independently
inspectable:

```
data/mockup_data.csv
    -> python -m src.main            validation, metrics, business rules
    -> output/analysis.json          every figure, every rule flag
    -> python -m src.generate_brief  structured payload -> Claude
    -> output/march_2026_sop_brief.md
```

`python -m src.main` needs no API key. If validation fails it prints every problem it found
and exits non-zero without writing an output file.

`python -m src.generate_brief` reads `analysis.json`, sends a reduced payload to the model
with `prompts/production_prompt.md` as the system prompt, and writes the brief. It never
modifies `analysis.json` — if the model call fails, the deterministic analysis is left
intact. `--dry-run` prints the exact payload without calling the API, which is the fastest
way to see what the model does and does not receive.

Each SKU record in `analysis.json` carries its computed metrics, its rule flags, and a
`rules_applied` list, so any figure in the brief can be traced back through *source data →
calculation → business rule → narrative*.

**Credentials.** The API key is read from `ANTHROPIC_API_KEY` and is never logged, printed,
or included in error output. `.env` is git-ignored. A production deployment should use a
least-privilege key held in a managed secret store rather than a local file.

## Prompt Evolution

### Initial prompt — `prompts/initial_prompt.md`

AI was first used as a reasoning partner, not a code generator. Before anything was built,
the exploratory prompt was used to understand the business question, identify the decisions
the executive actually makes, separate deterministic work from judgment, surface the rules
and exceptions, identify what the data cannot support, and challenge the proposed approach
rather than agree with it.

### Production prompt — `prompts/production_prompt.md`

Once the deterministic layer existed and was tested, the AI's job was narrowed sharply. The
production model receives validated, pre-computed metrics — never the raw spreadsheet — and
is explicitly forbidden from recalculating them.

The split is deliberate:

- **Arithmetic should be deterministic.** Stock cover and revenue opportunity must give the
  same answer every run, and must be testable. A language model is the wrong tool for that.
- **Business rules should be explicit.** The Propolis phase-out and the MGO 1700+ 3-month
  target are enforced in code, so they cannot be forgotten under a long prompt.
- **AI is genuinely useful for synthesis.** Weighing revenue at stake against cover, trend,
  and open orders — and explaining that reasoning to a non-technical reader — is where the
  model adds real value.
- **This reduces hallucination and improves auditability.** Every figure in the brief exists
  in `analysis.json` first. A reviewer can check the brief against the JSON line by line.

### What changed after the first generated brief

The first output was reviewed against the requirements before being accepted. Two real
problems appeared, and both led to prompt changes:

1. **It invented an aggregate.** The summary claimed a dollar total for "revenue behind the
   SKUs below target cover" — a figure that appears nowhere in the payload, and which was
   wrong. The original instruction said "do not perform arithmetic", which the model read
   as "do not recompute the given metrics" rather than "do not add them together". The
   prompt now has a separate, explicit **do not aggregate** rule: no sums, no family totals,
   no portfolio figures, and every number in the brief must appear verbatim in the payload
   for a single SKU.
2. **It quantified a gap it had not been given**, describing the open MGO 1700+ order as
   "roughly half of what the run rate requires". The prompt now requires that an
   insufficient purchase order be described by quoting projected cover against target,
   without estimating the shortfall.

It also ran long at 1,205 words against a 700–900 target. The length instruction is now a
hard 900-word limit with an explicit reason, and `src/generate_brief.py` enforces a
1,000-word ceiling in code — an over-long brief is treated as a generation failure rather
than written out. Length is the most common way this output degrades, so it is worth
failing on.

### Review of the second version

The regenerated brief was reviewed again rather than accepted. Four further corrections were
made, and three of them are about analytical discipline rather than formatting:

1. **A factual error in the summary.** It claimed "five SKUs sit below target cover, and all
   five are SKUs with nothing inbound" — which the previous bullet contradicted, since
   MGO 1700+ is below target *and* has 400 units inbound. Corrected to state the split
   explicitly — though the count itself was still wrong, and was only caught in the third
   review below.
2. **Two inferences stronger than the data.** "Customers appear to be trading up" assumes
   customer-level behaviour we have no cohort data for, and "the family is establishing
   itself, not riding launch novelty" claims more than three months can show. Both were
   replaced with claims the data actually supports, each stating the limitation.
3. **Operational assumptions presented as instructions.** "Same PO as #1", "one blend
   replenishment", "increase the existing order", and "redeploy that capital" all presume
   shared suppliers, amendable purchase orders, and working-capital authority that the
   dataset does not confirm. The decisions were kept; the phrasing became "replenish now"
   and "review whether the existing PO can be increased."
4. **Length.** It was still 947 words against the stated 900 limit. Publishing a brief that
   exceeds the limit the system claims to enforce is an easy inconsistency for a reviewer to
   catch.

### Review of the third version

A structured contradiction review of the whole repository was run before submission, and it
found errors the earlier passes had missed — including one the previous review section had
claimed to fix:

1. **The below-target count was wrong.** The brief said five SKUs were below target cover;
   `analysis.json` has six. The previous correction fixed the *shape* of the sentence
   (separating out MGO 1700+) without rechecking the count.
2. **A month label was wrong.** The brief described the Bioactive trend as "measured from
   February". M2 is January 2026. The percentages were right and the label was not, which is
   the more dangerous kind of error because the figures pass a numeric check.
3. **Two superlatives contradicted the brief's own content.** "The fastest-growing products
   in the range" was stated while Propolis at +40% appears four lines later, and "all three
   500g SKUs are among the fastest growing" was untrue of MGO 263+ 500g at +23.0% (9th of
   12). Both were narrowed to what the data supports.
4. **The #1 reorder and the watchlist contradicted each other** on which SKU carried the
   largest revenue without a shipment behind it. The ranking claim is now scoped to
   below-target SKUs.

Three of these were narrative errors that the figure-tracing check could not catch, because
every individual number was correct. That gap is why `tests/test_brief_consistency.py` now
exists alongside a human read: it asserts the sections, the 900-word limit, that every dollar
figure and percentage traces to `analysis.json`, that at least three reorders are ranked in
order, and that the phase-out SKU stays out of the ranking. It cannot catch a wrong month
label, and the README should not pretend otherwise.

The final brief is 869 words including the methodology footer, inside the stated limit.

## Where AI Helped, and Where It Should Not Be Trusted

**Where AI helped**

- Decomposing the business problem and pressure-testing the framing before any code existed.
- Challenging assumptions — particularly around what the dataset can and cannot support.
- Exploring the architecture and where the deterministic/judgment boundary should sit.
- Drafting and refining the structure of the executive narrative.
- Interpreting competing commercial signals: revenue at stake versus cover versus trend
  versus an existing purchase order.

**Where AI should not be trusted**

- Inventory calculations and cover arithmetic.
- Revenue arithmetic, including aggregation — this failed in practice on the first run.
- Enforcing hard business rules such as the Propolis phase-out threshold or the MGO 1700+
  target cover.
- Any financial conclusion the data does not support. The model was explicitly blocked from
  discussing margin, CAC, retention, or profitability, none of which exist in the dataset.

**Manual judgment**

The architecture, the placement of the AI boundary, the encoding of business rules, the
validation strategy, and the decision to reject three successive drafts of the brief were all
human calls. The automated checks in `tests/test_brief_consistency.py` catch invented
figures, missing sections, length drift, and business-rule violations — but three of the
errors found in the final review were narrative rather than numeric, and only a human read
found them. Automated verification narrows what has to be read carefully; it does not
replace reading it.

## Repository Structure

```
README.md                       Business problem, system design, AI boundaries, data limits
requirements.txt                Dev dependency (pytest); the pipeline itself is stdlib-only
.env.example                    Template for ANTHROPIC_API_KEY
.gitignore                      Excludes .env and Python build artefacts
data/mockup_data.csv            Supplied mock dataset, unmodified
docs/assumptions.md             Manukora's rules vs. assumptions made during implementation
docs/morning_intelligence_brief.md  Part 2 — daily executive brief architecture
prompts/initial_prompt.md       Exploratory prompt used to frame the problem before building
prompts/production_prompt.md    System prompt used to generate the briefing
src/__init__.py                 Package marker
src/validation.py               Schema, type and business-range checks; fails loudly
src/metrics.py                  Demand, revenue opportunity, stock cover, trend, order state
src/business_rules.py           Manukora's explicit rules and exceptions, isolated for review
src/main.py                     Deterministic pipeline; writes output/analysis.json
src/llm_client.py               Minimal Anthropic Messages API client, stdlib only
src/generate_brief.py           Builds the payload, calls the model, writes the brief
tests/__init__.py               Package marker
tests/test_analysis.py          Tests for the calculations and rules that carry business risk
tests/test_brief_consistency.py Checks the generated brief against analysis.json
output/analysis.json            Generated structured analysis
output/march_2026_sop_brief.md  Generated executive briefing
```

## Current Status

Both parts are complete.

**Part 1** — validated data → deterministic analysis → structured LLM input → executive
briefing, with tests and a generated brief in `output/`.

**Part 2** — the Morning Intelligence Brief architecture is in
[`docs/morning_intelligence_brief.md`](docs/morning_intelligence_brief.md): a daily push
brief built on Shopify, Amazon Seller Central and Cin7, using the same boundary as Part 1 —
n8n orchestrates, Postgres holds history, Python/SQL detects signals deterministically, and
Claude prioritizes and explains. It covers the traveling-executive timing problem without
tracking anyone, failure handling where stale data must never read as a business decline,
noise control, and rough operating cost.

The system deliberately does not compute a priority score. Reorder *eligibility* is
deterministic and lives in code; reorder *priority* — weighing revenue at stake against
trend, cover, and open orders — is business judgment and is left to the synthesis layer,
where the reasoning is stated in words the executive can argue with, rather than hidden
inside a weighted formula nobody can audit.

