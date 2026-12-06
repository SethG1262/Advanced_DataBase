-- Compare the transaction grain and every mapped field in one source snapshot.
WITH expected AS (
    SELECT s.sale_id, s.completed_on, l.property_id, l.agent_id, l.listing_id,
           l.asking_price, s.sale_price
    FROM tre.sale_transaction s
    JOIN tre.offer o USING (offer_id) JOIN tre.listing l USING (listing_id)
), diffs AS (
    (SELECT * FROM expected EXCEPT SELECT * FROM tre_dw.fact_sale)
    UNION ALL
    (SELECT * FROM tre_dw.fact_sale EXCEPT SELECT * FROM expected)
)
SELECT (SELECT count(*) FROM tre.sale_transaction) AS source_sales,
       (SELECT count(*) FROM expected) AS joined_sales,
       (SELECT count(*) FROM tre_dw.fact_sale) AS fact_sales,
       (SELECT count(*) FROM diffs) AS mismatched_rows,
       (SELECT sum(sale_price_cad) FROM tre_dw.fact_sale) AS total_sale_cad;
SELECT count(*) AS property_rows,
       count(*) FILTER (WHERE d.ev_charger IS DISTINCT FROM
         (pf.features #>> '{parking,ev_charger}')::boolean) AS ev_mismatches,
       count(*) FILTER (WHERE d.ev_charger IS NULL) AS unknown_ev
FROM tre_dw.dim_property d JOIN tre.property p USING(property_id)
LEFT JOIN tre_p3.property_features pf USING(property_id);
