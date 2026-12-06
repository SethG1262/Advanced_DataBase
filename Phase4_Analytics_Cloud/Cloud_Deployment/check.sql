-- One ordered result set for baseline / after-restore comparison. The sentinel is fixed.
SELECT metric, value FROM (
    VALUES
        ('rows.dim_date', (SELECT count(*)::text FROM tre_dw.dim_date)),
        ('rows.dim_property', (SELECT count(*)::text FROM tre_dw.dim_property)),
        ('rows.dim_agent', (SELECT count(*)::text FROM tre_dw.dim_agent)),
        ('rows.fact_sale', (SELECT count(*)::text FROM tre_dw.fact_sale)),
        ('total.sale_price_cad', (SELECT coalesce(sum(sale_price_cad),0)::text FROM tre_dw.fact_sale)),
        ('known.sale_1', (SELECT concat_ws('|',sale_id,date_key,property_id,agent_id,listing_id,
                                           asking_price_cad,sale_price_cad)
                          FROM tre_dw.fact_sale WHERE sale_id=1))
) AS result(metric,value) ORDER BY metric;
