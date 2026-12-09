# Olist E-commerce Analysis

A portfolio project exploring sales, delivery times and customer behaviour using the Brazilian Olist dataset (2016–2018).

Tools: SQLite, Python (pandas), Plotly and Excel.

![Sales dashboard](images/page1_executive.png)

## Results

| Metric | Value |
|---|---:|
| Orders in the source data | 99,441 |
| Orders included in sales analysis | 98,199 |
| Item sales (BRL) | 13,494,400.74 |
| Average order value (BRL) | 137.42 |
| On-time delivery | 93.23% |
| Repeat customers | 3.04% |
| Average review score | 4.09 / 5 |

- Late orders received an average rating of 2.27, compared with 4.29 for on-time orders.
- Health & beauty had the highest item sales (BRL 1.26 million).
- 13 of 25 data quality checks flagged issues, including multiple reviews per order and missing product categories.

See the [findings and recommendations](docs/insights_and_recommendations.md) for the details.

## Data model

```mermaid
erDiagram
    dim_customer ||--o{ fact_orders : customer_key
    dim_date ||--o{ fact_orders : date_key
    fact_orders ||--o{ fact_sales : order_id
    dim_product ||--o{ fact_sales : product_key
    dim_seller ||--o{ fact_sales : seller_key
```

Orders and order items are stored separately to avoid counting the same payment or review several times. Customer analysis uses `customer_unique_id` because `customer_id` is specific to an order. Sales are based on item prices, excluding freight, invalid items and orders marked canceled or unavailable.

## Files

- [`mac/run.py`](mac/run.py) — loads the CSVs, runs SQL checks and exports the results.
- [`mac/sql/model.sql`](mac/sql/model.sql) — creates the tables and reporting views.
- [`mac/sql/checks.json`](mac/sql/checks.json) — 25 data quality queries.
- [`mac/analysis.ipynb`](mac/analysis.ipynb) — notebook with SQL results and reconciliation.
- [`results/report.xlsx`](results/report.xlsx) — Excel report.
- [`results/dashboard.html`](results/dashboard.html) — download and open locally in a browser.
- [`docs/business_requirements.md`](docs/business_requirements.md) — questions and KPI definitions.

Other dashboard pages: [Delivery](images/page2_delivery.png) · [Customers](images/page3_customers.png) · [Data quality](images/page4_quality.png).

## Run locally

Download the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and put the nine CSV files in `data/raw/`. From the project folder, run:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r mac/requirements.txt
python mac/run.py
```

This creates the local SQLite database, CSV reports and HTML dashboard. The included Excel workbook is a snapshot of the original run, not automatically refreshed. To open the notebook after building the database:

```bash
jupyter notebook mac/analysis.ipynb
```

## Notes

Sales, order counts and average order value agree between SQL, an independent pandas calculation and the monthly exports. The Excel snapshot also matches these totals. Delivery and review results show an association, not causation. The first and last months have sparse observations, and there is no returns table in the dataset.

Data source: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0, as documented by the supplied project). Raw CSVs and customer-level outputs are excluded. This version was run with SQLite and Plotly, not SQL Server or Power BI. Initial code and analysis were prepared with AI assistance.
