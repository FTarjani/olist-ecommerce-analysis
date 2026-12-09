# Implementation notes

- The executed version uses SQLite and Plotly. No SQL Server execution, PBIX file or native Excel PivotTable is included.
- SQLite dimension keys are logical relationships supported by indexes, not enforced foreign keys.
- The data quality log lists proposed actions as well as detected issues. The model deduplicates items and orders, keeps the latest review, handles unknown dimensions and excludes invalid items. Other issues remain flagged.
- The RFM view calculates recency, frequency and monetary value. Segment labels use recency and frequency thresholds rather than all three scores.
- The Excel report is a static snapshot. Rebuilding the database does not update it.
- Raw data, the full database and customer-level RFM exports stay local.
