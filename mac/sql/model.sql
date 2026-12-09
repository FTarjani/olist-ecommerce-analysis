-- SQLite port: order grain and item grain remain separate. Money stored as integer cents.
CREATE TABLE dim_customer AS
SELECT customer_unique_id AS customer_key, MAX(customer_state) AS state
FROM stg_customers WHERE customer_unique_id IS NOT NULL GROUP BY customer_unique_id;
CREATE UNIQUE INDEX dc ON dim_customer(customer_key);
CREATE TABLE dim_product AS
SELECT p.product_id AS product_key, COALESCE(MAX(t.product_category_name_english),MAX(p.category_pt),'unknown') AS category
FROM stg_v_products p LEFT JOIN stg_category_translation t ON p.category_pt=t.product_category_name GROUP BY p.product_id;
CREATE UNIQUE INDEX dp ON dim_product(product_key);
CREATE TABLE dim_seller AS SELECT seller_id AS seller_key, MAX(seller_state) AS state FROM stg_sellers GROUP BY seller_id;
CREATE UNIQUE INDEX ds ON dim_seller(seller_key);
CREATE TABLE dim_date AS
WITH RECURSIVE dates(d) AS (SELECT MIN(date(purchase_ts)) FROM stg_v_orders UNION ALL SELECT date(d,'+1 day') FROM dates WHERE d < (SELECT MAX(date(purchase_ts)) FROM stg_v_orders))
SELECT d AS date_key, substr(d,1,7) AS year_month, CAST(strftime('%Y',d) AS INTEGER) AS year FROM dates WHERE d IS NOT NULL;
CREATE UNIQUE INDEX dd ON dim_date(date_key);
CREATE TABLE fact_sales AS
WITH ranked AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY order_id,order_item_id ORDER BY rowid) rn FROM stg_v_order_items),
orders AS (SELECT DISTINCT order_id FROM stg_v_orders WHERE purchase_ts IS NOT NULL)
SELECT i.order_id,i.order_item_id,COALESCE(p.product_key,'unknown') product_key,COALESCE(s.seller_key,'unknown') seller_key,
 CAST(ROUND(i.price*100) AS INTEGER) price_cents, CAST(ROUND(i.freight_value*100) AS INTEGER) freight_cents
FROM ranked i JOIN orders o USING(order_id) LEFT JOIN dim_product p ON p.product_key=i.product_id LEFT JOIN dim_seller s ON s.seller_key=i.seller_id
WHERE rn=1 AND i.order_item_id IS NOT NULL AND i.price>0 AND i.freight_value>=0;
CREATE UNIQUE INDEX fs ON fact_sales(order_id,order_item_id);
INSERT INTO dim_customer SELECT 'unknown','unknown' WHERE NOT EXISTS (SELECT 1 FROM dim_customer WHERE customer_key='unknown');
INSERT INTO dim_product SELECT 'unknown','unknown' WHERE NOT EXISTS (SELECT 1 FROM dim_product WHERE product_key='unknown');
INSERT INTO dim_seller SELECT 'unknown','unknown' WHERE NOT EXISTS (SELECT 1 FROM dim_seller WHERE seller_key='unknown');
CREATE TABLE fact_orders AS
WITH o AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY order_id ORDER BY purchase_ts,rowid) rn FROM stg_v_orders WHERE order_id IS NOT NULL AND purchase_ts IS NOT NULL),
c AS (SELECT customer_id,MAX(customer_unique_id) customer_key,MAX(customer_state) state FROM stg_customers GROUP BY customer_id),
i AS (SELECT order_id,COUNT(*) n,SUM(price_cents) revenue_cents,SUM(freight_cents) freight_cents FROM fact_sales GROUP BY order_id),
p AS (SELECT order_id,SUM(CAST(ROUND(payment_value*100) AS INTEGER)) payment_cents FROM stg_v_order_payments GROUP BY order_id),
r AS (SELECT *,ROW_NUMBER() OVER(PARTITION BY order_id ORDER BY review_answer_ts DESC,review_creation_ts DESC,review_id DESC,rowid DESC) rn FROM stg_v_order_reviews)
SELECT o.order_id,COALESCE(c.customer_key,'unknown') customer_key,COALESCE(c.state,'unknown') state,date(o.purchase_ts) date_key,
 o.purchase_ts,o.approved_ts,o.carrier_ts,o.delivered_ts,o.estimated_ts,o.order_status,
 COALESCE(i.revenue_cents,0) revenue_cents,COALESCE(i.freight_cents,0) freight_cents,p.payment_cents,
 CASE WHEN r.review_score BETWEEN 1 AND 5 THEN r.review_score END review_score,
 CASE WHEN o.order_status='delivered' AND o.delivered_ts>=o.purchase_ts AND date(o.estimated_ts)>=date(o.purchase_ts) THEN CAST(julianday(date(o.delivered_ts))-julianday(date(o.estimated_ts)) AS INTEGER) END delay_days,
 CASE WHEN o.order_status='delivered' AND o.delivered_ts>=o.purchase_ts AND date(o.estimated_ts)>=date(o.purchase_ts) THEN date(o.delivered_ts)>date(o.estimated_ts) END is_late,
 CASE WHEN o.order_status IS NOT NULL AND o.order_status NOT IN ('canceled','unavailable') AND i.n>0 THEN 1 ELSE 0 END is_valid_sale
FROM o LEFT JOIN c USING(customer_id) LEFT JOIN i USING(order_id) LEFT JOIN p USING(order_id) LEFT JOIN r ON r.order_id=o.order_id AND r.rn=1 WHERE o.rn=1;
CREATE UNIQUE INDEX fo ON fact_orders(order_id);
CREATE INDEX foc ON fact_orders(customer_key,date_key);
CREATE VIEW monthly_sales AS
WITH m AS (SELECT d.year_month, SUM(CASE WHEN o.is_valid_sale=1 THEN o.revenue_cents ELSE 0 END)/100.0 revenue, SUM(CASE WHEN o.is_valid_sale=1 THEN 1 ELSE 0 END) orders FROM (SELECT DISTINCT year_month FROM dim_date) d LEFT JOIN fact_orders o ON substr(o.date_key,1,7)=d.year_month GROUP BY d.year_month)
SELECT m.*, revenue/NULLIF(orders,0) aov, 100*(revenue-LAG(revenue) OVER(ORDER BY year_month))/NULLIF(LAG(revenue) OVER(ORDER BY year_month),0) mom_pct, 100*(revenue-LAG(revenue,12) OVER(ORDER BY year_month))/NULLIF(LAG(revenue,12) OVER(ORDER BY year_month),0) yoy_pct FROM m;
CREATE VIEW category_performance AS
WITH oc AS (SELECT o.order_id,p.category,SUM(s.price_cents) cents,MAX(o.review_score) score FROM fact_sales s JOIN fact_orders o USING(order_id) JOIN dim_product p ON p.product_key=s.product_key WHERE o.is_valid_sale=1 GROUP BY o.order_id,p.category)
SELECT category,SUM(cents)/100.0 revenue,COUNT(*) orders,COUNT(score) reviewed_orders,AVG(score) avg_review,100.0*SUM(CASE WHEN score<=2 THEN 1 ELSE 0 END)/NULLIF(COUNT(score),0) bad_review_pct FROM oc GROUP BY category;
CREATE VIEW delivery_vs_review AS SELECT CASE WHEN is_late=0 THEN 'On time' ELSE 'Late' END delivery,COUNT(*) orders,COUNT(review_score) reviewed_orders,AVG(review_score) avg_review,100.0*SUM(CASE WHEN review_score<=2 THEN 1 ELSE 0 END)/NULLIF(COUNT(review_score),0) bad_review_pct FROM fact_orders WHERE is_late IS NOT NULL GROUP BY is_late;
CREATE VIEW delivery_by_state AS SELECT state,COUNT(*) delivered_orders,100.0*AVG(is_late) late_pct FROM fact_orders WHERE is_late IS NOT NULL GROUP BY state;
CREATE VIEW delivery_stages AS SELECT is_late,COUNT(*) orders,AVG(julianday(carrier_ts)-julianday(purchase_ts)) days_to_carrier,AVG(julianday(delivered_ts)-julianday(carrier_ts)) days_in_transit FROM fact_orders WHERE is_late IS NOT NULL AND carrier_ts>=purchase_ts AND delivered_ts>=carrier_ts GROUP BY is_late;
CREATE VIEW customer_rfm AS WITH c AS (SELECT customer_key,CAST(julianday((SELECT MAX(date_key) FROM fact_orders WHERE is_valid_sale=1))-julianday(MAX(date_key)) AS INTEGER) recency,COUNT(*) frequency,SUM(revenue_cents)/100.0 monetary FROM fact_orders WHERE is_valid_sale=1 AND customer_key<>'unknown' GROUP BY customer_key), scored AS (SELECT *,CUME_DIST() OVER(ORDER BY recency DESC) r,CUME_DIST() OVER(ORDER BY frequency) f,CUME_DIST() OVER(ORDER BY monetary) m FROM c) SELECT *,CASE WHEN r>=.7 AND f>=.7 AND frequency>1 THEN 'Loyal / recent' WHEN r>=.7 THEN 'Recent' WHEN r<.3 THEN 'At risk' ELSE 'Other' END segment FROM scored;
CREATE VIEW retention_cohort AS WITH a AS (SELECT DISTINCT customer_key,substr(date_key,1,7) activity FROM fact_orders WHERE is_valid_sale=1 AND customer_key<>'unknown'), b AS (SELECT customer_key,MIN(activity) cohort FROM a GROUP BY customer_key), sizes AS (SELECT cohort,COUNT(*) cohort_size FROM b GROUP BY cohort), offsets(n) AS (SELECT 0 UNION ALL SELECT 1 UNION ALL SELECT 2 UNION ALL SELECT 3 UNION ALL SELECT 4 UNION ALL SELECT 5 UNION ALL SELECT 6), active AS (SELECT cohort, (CAST(substr(activity,1,4) AS INT)-CAST(substr(cohort,1,4) AS INT))*12+CAST(substr(activity,6,2) AS INT)-CAST(substr(cohort,6,2) AS INT) n,COUNT(*) customers FROM a JOIN b USING(customer_key) GROUP BY cohort,n) SELECT s.cohort,o.n months_since_first,s.cohort_size,COALESCE(a.customers,0) active_customers,100.0*COALESCE(a.customers,0)/s.cohort_size retention_pct FROM sizes s CROSS JOIN offsets o LEFT JOIN active a ON a.cohort=s.cohort AND a.n=o.n WHERE strftime('%Y-%m',date(s.cohort||'-01','+'||o.n||' months')) <= (SELECT MAX(activity) FROM a);
