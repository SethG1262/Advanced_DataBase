SELECT sale_id, completed_on, municipality, property_type, ev_charger,
       asking_price_cad, sale_price_cad
FROM tre_dw.dashboard_sales
ORDER BY completed_on, sale_id;
