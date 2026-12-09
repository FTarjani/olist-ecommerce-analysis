# Analysis scope

The aim is to build a sales and delivery report for a fictional marketplace management team using the public Olist dataset. The questions are:

- How do monthly item sales, orders and average order value change?
- Which product categories have the highest sales and low-review rates?
- How do delivery delays relate to customer reviews, and which delivery stages take longer?
- How many customers return, and how does repeat purchasing vary by cohort?
- Which data quality issues could affect reporting?

## KPI definitions

| Metric | Definition |
|---|---|
| Valid sales order | Non-null status other than canceled or unavailable; at least one valid item |
| Valid item | Unique order/item pair, positive price, non-negative freight, linked to an order with a purchase timestamp |
| Item sales | Sum of valid item prices for valid sales orders, excluding freight |
| AOV | Item sales divided by valid sales orders |
| Assessable delivery | Delivered order with delivery timestamp at or after purchase and estimated delivery date on or after purchase day |
| Late delivery | Actual delivery calendar day after estimated delivery day |
| On-time rate | On-time deliveries divided by assessable deliveries |
| Review score | Most recent review per order, counted only if its score is between 1 and 5 |
| Low review rate | Reviewed orders scoring 1 or 2 divided by reviewed orders in the group |
| Repeat customer rate | Known customers with at least two valid orders divided by known customers with valid sales |

## Reporting

`monthly_sales` and `category_performance` cover sales; `delivery_vs_review`, `delivery_by_state` and `delivery_stages` cover logistics. `customer_rfm` and `retention_cohort` cover customers. `dq_issues` stores the data quality results.

Amounts are in BRL. Item sales are not platform profit or net revenue. The dataset does not identify returns. Category-level review metrics describe orders containing the category; multi-category orders may appear in several groups. Repeat purchasing is measured within the observed period, not lifetime retention.
