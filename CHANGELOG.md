# Changelog

## Prompt v2

Prompt v1 scored 28/30 on the evaluation set. The two misses showed opposite under-rating patterns: A04 was rated `low` instead of `medium` because the model treated server-side filtering on an existing Postgres field as localised work, and B08 was rated `medium` instead of `high` because the model treated production-scale ORM/index performance work as bounded backend-only work.

Prompt v2 keeps the same overall rubric but adds two calibration rules. First, React request changes plus Django query/view behaviour changes should not be rated `low` merely because the database field already exists. Second, production-scale performance and indexing work should be treated as `high` when large data volume is combined with ORM query-plan changes, Postgres index migrations, realistic load validation, availability risk, or rollback-sensitive database changes, even if the implementation appears backend-only.
