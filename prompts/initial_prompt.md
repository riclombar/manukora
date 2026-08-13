# Initial Exploratory Prompt

## Why this file exists

The first use of AI on this project was not to generate the implementation.

Writing code first would have meant encoding assumptions before knowing which parts of the
problem are deterministic, which are judgment, and which cannot be answered by the data at
all. So the first prompt was used to reason about the problem: what decision the executive
is actually making, what the data supports, and what the minimum system needs to be.

The objectives of this first pass were to:

1. understand the business question behind the request
2. identify the decisions the executive actually needs to make
3. separate deterministic calculation from judgment
4. surface business rules and exceptions
5. identify missing information
6. establish what the data can and cannot support
7. propose a minimal architecture before implementation

This is exploratory reasoning. It is **not** the production prompt. The production prompt —
the one the automation will use to generate the briefing — will be written later, once the
calculations, the output schema, and the business rules exist and have been tested.

---

## The prompt

> **Do not write any code yet.** I want to reason about this problem before implementing it.
> If you start producing an implementation, stop.
>
> **Context**
>
> Manukora is a New Zealand honey and wellness brand selling into the US through Shopify,
> Amazon, and retail. They run a monthly S&OP process reviewing sales, stock, demand
> signals, and reorder decisions. Today it is manual: data goes into spreadsheets and
> someone turns it into a meeting narrative.
>
> I need to build an automation that converts a monthly sales and inventory extract into an
> executive briefing readable in five minutes. It must prioritize decisions, not summarize
> a spreadsheet.
>
> The available data is one row per SKU with: four months of unit sales split by Shopify and
> Amazon, stock on hand, units on order, months until that order arrives, target months of
> cover, and retail price.
>
> [Paste dataset and stated business rules here.]
>
> **Analyze the following, in order:**
>
> 1. **The business problem.** What decision is the executive actually making in this
>    meeting? What would make the briefing worth reading versus ignorable?
> 2. **Available inputs.** What does each field genuinely tell us, and what does it not?
> 3. **Required decisions.** What specific decisions must the output support? What is the
>    minimum set of outputs that supports them?
> 4. **Deterministic rules.** Which calculations are pure arithmetic or explicit policy and
>    therefore belong in code, not in a language model?
> 5. **Judgment-based decisions.** Where does the data give competing or ambiguous signals
>    that require interpretation rather than computation?
> 6. **Exceptions.** Which SKUs or rules break the general pattern, and how should each be
>    handled?
> 7. **Missing data.** What information would materially change these recommendations if we
>    had it? Distinguish nice-to-have from decision-changing.
> 8. **Failure risks.** How could this system produce a confident but wrong brief? What
>    would make an executive stop trusting it?
> 9. **Minimal architecture.** Propose the simplest pipeline that solves this well. Be
>    explicit about where deterministic logic ends and language-model synthesis begins.
>
> **Then challenge me.**
>
> Do not simply agree with the framing above. Tell me:
>
> - where my proposed split between code and LLM is wrong or arbitrary
> - which of my assumptions are doing hidden work
> - what I am likely to get wrong because the data looks more complete than it is
> - what I should cut to keep this small
>
> Be specific. If you think the whole approach is wrong, say so and explain why.

---

## Next step

Once the reasoning above is settled, the following are implemented and tested before any
production prompt is written:

- the deterministic calculation layer
- the business-rule layer
- the structured analysis schema passed to the LLM

The production prompt is then written against that schema, so the model is constrained to
the numbers the system computed rather than free to produce its own.
