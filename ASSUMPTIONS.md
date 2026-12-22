# Assumptions

- All raw timestamps are normalized to fixed UTC+05:30 IST. Rows whose `source_system` is `legacy_pos` or whose text ends in `Z` are UTC and receive a +05:30 conversion.
- Night means 00:00:00–03:59:59 IST; day means all remaining hours.
- Since launch begins 2026-09-28 00:00:00 IST.
- Only cleaned, delivered orders are used except Q10 and Q11.
- A delivered-then-refunded order remains in delivered orders; its linked refund reduces net revenue. Refund sensitivity excludes refunded orders entirely.
- Net revenue follows the supplied cost sheet: 22% of `(GMV - discount)` plus delivery fee, minus refunded GMV. Discounts are removed before the goods margin.
- Rider cost is the hourly rider cost from `cost_rider_by_hour.csv`. Packaging cost is INR 7.00 per order.
- Night store cost is allocated across every night-enabled store-night since launch, including zero-order nights, at INR 2,300 per night.
