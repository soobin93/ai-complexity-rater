# AI Complexity Rater

A small Claude-powered classifier for routing AI coding tasks by implementation complexity. It rates React, Django, and Postgres task descriptions as `low`, `medium`, or `high`, then returns a short rationale and confidence score.

The project focuses on the parts that make an LLM classifier useful in practice: a versioned prompt, a labelled evaluation set, saved evaluation runs, and a cost analysis for model-routing decisions. The current `v2` prompt scores 29/30 on the included evaluation set and fixes the observed under-rating failures from `v1`.

## What It Demonstrates

- Prompt iteration based on measured failure cases, not abstract prompt polishing.
- Structured JSON output validation with retry/repair behaviour.
- A reproducible evaluation harness with clear, boundary, and adversarial examples.
- Practical routing economics for choosing cheaper or stronger execution models.

## Quickstart

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY
python -m complexity_rater "Add pagination to the React projects table."
```

The default prompt is `v2`. To reproduce saved runs, pass `--prompt-version v1` or `--prompt-version v2` to `evaluate.py`.

## Engineering Notes

- [CHANGELOG.md](CHANGELOG.md) documents the v1-to-v2 prompt revision.
- [cost_analysis.md](cost_analysis.md) covers routing economics and miscalibration risk.
- [MEMO.md](MEMO.md) contains the engineering reflection.
- [REFERENCES.md](REFERENCES.md) lists external sources used.

## Project Structure

```text
src/complexity_rater/   Core package
prompts/                Versioned rating prompts
tasks.json              Labeled evaluation set
evaluate.py             Evaluation harness
results/                Saved evaluation runs
```

## Model Choice

The rater uses Claude Sonnet because the rating is a routing control point: misclassification can cost more than the marginal savings from using a cheaper classifier.
