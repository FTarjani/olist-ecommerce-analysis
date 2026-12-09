# Findings

The analysis covers 99,441 source orders. After excluding canceled and unavailable orders and invalid items, 98,199 orders remain for sales reporting, with BRL 13.49 million in item sales.

## Delivery

6,534 of 96,470 assessable deliveries arrived late. The average rating was 2.27 for late orders and 4.29 for on-time orders. Among orders with reviews, 62.42% of late orders received a score of 1 or 2, compared with 9.27% of on-time orders.

For orders with valid logistics timestamps, late orders averaged 6.06 days before carrier hand-off and 27.89 days in transit. On-time orders averaged 3.03 and 7.98 days, respectively. A useful next step is to compare dispatch times and carrier performance by seller and region. These differences do not establish causation.

## Sales and customers

Health & beauty led item sales at BRL 1,255,695.13, followed by watches & gifts at BRL 1,198,185.21. Sales alone are insufficient to decide which category deserves more promotion; margin information would also be useful.

2,887 of 94,983 known sales customers placed more than one valid order (3.04%). Compare cohorts with similar observation periods before making decisions about retention.

## Data quality

13 of 25 checks flagged issues. For example, 547 orders had multiple reviews, 610 products had missing categories, and 249 matched orders had differences between item-plus-freight totals and payments. The model keeps one review per order, assigns missing categories to an unknown group and flags payment mismatches rather than assuming a cause. Counts from different checks can overlap.

SQL, independent pandas aggregation and the monthly exports agree on sales, orders and AOV. The Excel report is a matching snapshot. Detailed results are available in `results/data_quality.csv` and `results/reconciliation.csv`.
