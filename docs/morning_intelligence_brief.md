# Part 2 — Morning Intelligence Brief (Architecture)

A daily push message giving one executive the few things that need their attention.
Architecture only.

The design principle is subtraction. The brief carries **at most three items**, often fewer.
If nothing material happened, the correct output is *"No material issues require executive
attention this morning."*

## Architecture

```
Shopify · Amazon Seller Central · Cin7
        ↓  n8n — connectors, scheduling, retries, backoff
normalized daily snapshots
        ↓  PostgreSQL — history, state, freshness metadata, audit trail
Python / SQL — deltas, thresholds, baselines, anomaly detection
        ↓  structured candidate signals (typically 0–10)
Claude — prioritization, synthesis, executive explanation
        ↓  Slack DM (email fallback)
Morning Intelligence Brief
```

Same boundary as Part 1, for the same reason.

- **n8n** orchestrates: credentials, scheduling, retries, run alerts. It moves data; it
  decides nothing.
- **PostgreSQL** makes "what changed" answerable. Without stored history there is no
  baseline, no deduplication, and no audit trail.
- **Python/SQL** owns every number and rule — deltas, cover, thresholds, anomaly detection.
- **Claude** receives only candidate signals with their computed figures, and decides what
  leads, what is dropped, and how to explain it. It never sees raw events and never
  calculates a metric.

## Data sources (MVP)

- **Shopify** — DTC orders, units and revenue by SKU, refunds and cancellations.
- **Amazon Seller Central** — marketplace units and revenue, buy-box state, FBA inbound.
- **Cin7** — pooled inventory, purchase orders, arrival dates. This turns a sales spike into
  an inventory decision.

**Klaviyo** is the obvious next source once the brief is trusted.

## Signal detection

Deterministic, before the LLM sees anything:

- day- and week-over-week revenue or unit movement beyond threshold
- SKU anomalies against a trailing weekday-aware baseline (e.g. 28-day median)
- inventory cover deterioration, or cover crossing target
- projected stockout inside the supplier lead-time window
- purchase-order problems: missed arrival, quantity changed, cancelled
- channel divergence — Shopify and Amazon moving oppositely on one SKU
- refund or cancellation rate above baseline

Each signal carries its figures, baseline, and a materiality score used only to filter — the
ranking itself is left to Claude, in words, as in Part 1.

## Output

At most three items, each answering:

- **What changed** — the fact, with the figure.
- **Why it matters** — the commercial consequence.
- **What decision may be needed** — or explicitly, that none is needed yet.

No tables, no KPI roll-ups, no "everything else was normal" filler.

## Delivery timing without tracking anyone

Four preferences, set by the executive:

```
preferred_timezone          e.g. Pacific/Auckland
preferred_delivery_time     e.g. 07:00 local
temporary_timezone          e.g. America/Los_Angeles
temporary_timezone_expiry   date after which it reverts
```

A traveling executive sets a temporary timezone and an expiry; it reverts automatically, so
nobody must remember to undo it. No GPS, no IP geolocation, no calendar inference.

This is more reliable, not just more polite: IP lookup fails behind a VPN and cannot tell
"landed in LA" from "staying on NZ hours."

## Failure handling

Governing rule: **missing data must never read as a business decline.** A Shopify outage
looks like sales collapsing to zero.

Every source writes `last_successful_sync`. Before composing:

- **Stale source** → suppress signals depending on it, label the brief partial: *"Amazon
  data is 26 hours old; marketplace signals excluded."*
- **Partial pipeline run** → same treatment per source; never publish a silent partial.
- **Database unavailable** → no brief, operator alert.
- **Claude failure or malformed output** → deterministic signals still exist; send a plain
  fallback listing top signals with figures, marked unsynthesized. A schema check catches
  malformed responses first.
- **Delivery failure** → retry, fall back Slack → email, then alert the operator.

Operator alerts go to a separate channel; the executive never sees plumbing.

## Noise control

- **Materiality thresholds** calibrated on history, not guessed.
- **Trailing baselines** rather than fixed percentages, so seasonality is not news.
- **Persistence** for slow-moving signals — cover must drift two or three days before it is
  raised. One day of noise is not a trend.
- **Deduplication** — a signal already raised is not repeated until it worsens or resolves.
- **Feedback**: a useful/not-useful control per item, reviewed monthly to retune thresholds.
  Without it, thresholds decay and the brief gets ignored.

## Rough operating cost

Rough estimates; cost depends on volume, hosting, and existing subscriptions.

- **n8n** — self-hosted small instance, roughly $20–50/month, or n8n Cloud at plan rates.
- **PostgreSQL** — managed instance, roughly $20–50/month at this volume.
- **Claude** — one short daily call; a few dollars a month.
- **Source APIs** — access costs may depend on Manukora's existing Shopify, Amazon, and
  Cin7 setup.

Infrastructure dominates; the LLM is the cheapest part of this system.

## Security

Read-only credentials where the vendor supports them, scoped to minimum endpoints. Secrets in
a managed secret store, never in workflow JSON or logs. No customer-level PII reaches the
model — the brief is SKU-and-channel level. Audit logging of runs and deliveries.

## Growth extension

This brief answers *"what operational issue needs attention?"* Adding contribution margin,
acquisition cost, traffic and conversion, retention, and marketing spend would let a later
version answer *"where should we invest for incremental growth?"* — ranking on contribution
rather than revenue. Out of scope here.
