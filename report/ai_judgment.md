# AI Judgment Log

## Where AI accelerated the work

1. **Reproducible cleaning:** AI drafted the cleaning ledger and UTC/refund/test rules. I verified counts by independent pandas operations and reconciled the raw 340,249 rows through duplicate, test, and status filters.
2. **Cost engine:** AI built the rider/hour merge and store-night spine. I recomputed the 2,300-per-night allocation independently and checked the 896-store-night denominator.
3. **Experiment readout:** AI generated Welch, bootstrap, Mann-Whitney, and balance-table code. I cross-checked the mean difference and 95% bootstrap interval against pandas resampling.
4. **Reporting:** AI drafted the report and memo structure; I traced every headline number to an answer or analysis CSV.

## Concrete case where AI was wrong

AI's first margin draft treated all store-nights as weighted by order count rather than creating an explicit zero-order store spine. It was wrong because `GROUP BY store_id × night_date` on orders omitted store-nights with no orders. The corrected spine left-joins all night-enabled store × night combinations. The corrected cost allocation is **INR 70.23 per night order**, producing night fully loaded CM of **INR -34.44**. I caught it with a row-count reconciliation: the store-night spine has 896 rows (16 night-enabled stores × 56 dates), and summing allocated cost must equal total store-night cost of INR 2,060,800.
