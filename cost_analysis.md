# Cost Analysis

Pricing source: Anthropic API pricing page, accessed 2026-06-17. Standard API pricing used here, with no prompt caching, batch discount, fast mode, US-only inference multiplier, web search, or code execution charges included. All currency figures are USD. [Anthropic API pricing](https://platform.claude.com/docs/en/about-claude/pricing)

## 1. Per-Rating Routing Assumption

The complexity rater itself uses Claude Sonnet 4.6. The rater is a load-bearing routing control point: using the cheapest classifier is not worth it if misclassification causes expensive downstream quality failures.

| Complexity | Execution model | Justification |
|---|---|---|
| LOW | Claude Haiku 4.5 | Fastest and most cost-efficient model; suitable for localised tasks with clear existing patterns. |
| MEDIUM | Claude Sonnet 4.6 | Best balance of intelligence, cost, and speed for multi-file React/Django work with bounded risk. |
| HIGH | Claude Opus 4.8 | Intended for complex agentic coding and enterprise work; appropriate when blast radius, migration risk, security, or architecture uncertainty is high. |

Current standard pricing used:

| Model | Input | Output |
|---|---:|---:|
| Claude Haiku 4.5 | $1 / MTok | $5 / MTok |
| Claude Sonnet 4.6 | $3 / MTok | $15 / MTok |
| Claude Opus 4.8 | $5 / MTok | $25 / MTok |

## 2. Per-Task Economics

Formula:

```text
cost = (input_tokens / 1,000,000 * input_price) + (output_tokens / 1,000,000 * output_price)
```

| Call type | Model | Assumed input tokens | Assumed output tokens | Cost |
|---|---|---:|---:|---:|
| Complexity rating call | Sonnet 4.6 | 1,200 | 150 | $0.00585 |
| LOW task execution | Haiku 4.5 | 6,000 | 1,500 | $0.01350 |
| MEDIUM task execution | Sonnet 4.6 | 20,000 | 5,000 | $0.13500 |
| HIGH task execution | Opus 4.8 | 80,000 | 20,000 | $0.90000 |

Token assumptions. These are stated assumptions rather than measured usage; the evaluation harness records raw model responses but not provider token-usage metadata.

- A rating call includes the versioned rubric prompt, task description, optional structured context, and one short JSON response.
- A LOW execution task assumes a small localised edit with limited file context.
- A MEDIUM execution task assumes a multi-file frontend/backend change with test context and code output.
- A HIGH execution task assumes broader codebase context, migrations or architecture reasoning, more generated code, and more iterative explanation/debugging.
- These execution estimates model a single successful task execution pass. Real agentic coding runs may be higher if the runner performs multiple repair, test, or review loops.

## 3. Asymmetric Miscalibration Analysis

Assumptions:

- One project contains 50 task ratings.
- Task mix: 20 LOW, 20 MEDIUM, 10 HIGH.
- Every project pays for 50 rater calls.
- Hypothetical project revenue: $3,000. This models a non-trivial AI-assisted build or rewrite tier rather than a cheap hobby project.
- This is a model-cost-only margin view. It excludes salaries, infrastructure, support, rework, and non-model operating costs.

| Scenario | Routing behaviour | Execution cost | Rater cost | Total model cost | Model-only gross margin dollars | Model-only gross margin % of revenue |
|---|---|---:|---:|---:|---:|---:|
| Calibrated | 20 LOW, 20 MEDIUM, 10 HIGH | $11.9700 | $0.2925 | $12.2625 | $2,987.7375 | 99.5913% |
| Over-rates by one level | LOW -> MEDIUM, MEDIUM -> HIGH, HIGH stays HIGH | $29.7000 | $0.2925 | $29.9925 | $2,970.0075 | 99.0003% |
| Under-rates by one level | HIGH -> MEDIUM, MEDIUM -> LOW, LOW stays LOW | $1.8900 | $0.2925 | $2.1825 | $2,997.8175 | 99.9273% |

Impact versus calibrated:

| Scenario | Dollar impact | Revenue impact |
|---|---:|---:|
| Over-rating | -$17.7300 gross margin | -0.5910 percentage points of revenue |
| Under-rating | +$10.0800 model-cost savings before quality effects | +0.3360 percentage points of revenue before quality effects |

The under-rating scenario looks cheaper on a pure inference bill, but that is exactly why it is dangerous: the model-cost table does not price failed implementation, rework, delayed delivery, customer support, or churn. A quality-adjusted cost model would likely reverse the apparent savings once rework and churn are included.

## 4. Which Miscalibration Is More Dangerous?

Under-rating is usually the more dangerous business failure. It routes hard tasks to weak models, so the platform may ship bad code, miss hidden migration or security risks, or spend extra human/agent cycles repairing work that should have been routed correctly in the first place. Those failures are customer-visible and can damage trust in the product. The dollar savings in the table are therefore misleading; they exclude rework, support load, refunds, delayed delivery, and churn.

Over-rating is easier to measure because it shows up directly as inference spend. It is still a serious problem, especially for low-price or high-volume subscription tiers where repeatedly sending easy work to Opus-class models can erase margin. In the scenario above, systematic over-rating adds $17.73 per project, or 0.5910% of $3,000 revenue. At 10,000 projects, that would be $177,300 of avoidable model spend.

My default risk posture is therefore asymmetric: tolerate occasional over-rating on genuinely ambiguous, high-blast-radius work, but aggressively reduce systematic over-rating on clear LOW and MEDIUM tasks. For production, I would monitor both directions separately: under-rated HIGH tasks should trigger quality/rework alerts, while over-rated LOW tasks should trigger cost calibration alerts.
