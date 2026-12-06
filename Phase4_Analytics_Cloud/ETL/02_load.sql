-- Full transactional refresh for the course-size source. Run after creating the warehouse.
BEGIN ISOLATION LEVEL REPEATABLE READ;
LOCK TABLE tre_dw.fact_sale, tre_dw.dim_date, tre_dw.dim_property, tre_dw.dim_agent IN EXCLUSIVE MODE;
DELETE FROM tre_dw.fact_sale;
DELETE FROM tre_dw.dim_date;
DELETE FROM tre_dw.dim_property;
DELETE FROM tre_dw.dim_agent;
-- Fill whole months between the first and last completion, including days with no sales.
WITH bounds AS (
    SELECT date_trunc('month', min(completed_on)::timestamp) AS first_day,
           date_trunc('month', max(completed_on)::timestamp) + interval '1 month - 1 day' AS last_day
    FROM tre.sale_transaction
)
INSERT INTO tre_dw.dim_date
SELECT d::date, date_trunc('month', d)::date, extract(quarter FROM d), extract(year FROM d)
FROM bounds CROSS JOIN LATERAL generate_series(first_day, last_day, interval '1 day') AS days(d);
INSERT INTO tre_dw.dim_agent
SELECT agent_id, is_active FROM tre.agent;
INSERT INTO tre_dw.dim_property
SELECT p.property_id, p.municipality, p.property_type,
       (pf.features #>> '{parking,ev_charger}')::boolean
FROM tre.property p LEFT JOIN tre_p3.property_features pf USING (property_id);
INSERT INTO tre_dw.fact_sale
SELECT s.sale_id, s.completed_on, l.property_id, l.agent_id, l.listing_id,
       l.asking_price, s.sale_price
FROM tre.sale_transaction s
JOIN tre.offer o ON o.offer_id = s.offer_id
JOIN tre.listing l USING (listing_id);
-- A mismatch aborts the transaction, leaving the preceding warehouse snapshot available.
DO $$
BEGIN
    IF EXISTS (SELECT sale_id FROM tre.sale_transaction EXCEPT SELECT sale_id FROM tre_dw.fact_sale)
       OR EXISTS (SELECT sale_id FROM tre_dw.fact_sale EXCEPT SELECT sale_id FROM tre.sale_transaction)
       OR (SELECT sum(sale_price) FROM tre.sale_transaction) IS DISTINCT FROM
          (SELECT sum(sale_price_cad) FROM tre_dw.fact_sale) THEN
        RAISE EXCEPTION 'Sale keys or total CAD failed source reconciliation';
    END IF;
END $$;
SELECT (SELECT count(*) FROM tre.sale_transaction) AS source_sales,
       count(*) AS fact_rows, count(DISTINCT sale_id) AS distinct_sales,
       coalesce(sum(sale_price_cad),0) AS total_cad FROM tre_dw.fact_sale;
COMMIT;
