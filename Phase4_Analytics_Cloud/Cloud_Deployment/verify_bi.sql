BEGIN READ ONLY;
SELECT session_user AS authenticated_login, current_user AS initial_role,
       current_setting('default_transaction_read_only') AS default_read_only,
       current_setting('statement_timeout') AS timeout,
       pg_has_role(session_user, 'tre_p4_bi', 'SET') AS can_assume_bi;
SET LOCAL ROLE tre_p4_bi;
SELECT current_user as role, count(*) as sales, sum(sale_price_cad) as closed_cad,
 sum(asking_price_cad) as asked_cad, round(100*sum(sale_price_cad)/sum(asking_price_cad),2) as close_to_ask_pct,
 has_table_privilege(current_user,'tre_dw.fact_sale','SELECT') as direct_read,
 has_table_privilege(current_user,'tre_dw.fact_sale','INSERT') as can_insert,
 has_table_privilege(current_user,'tre_dw.fact_sale','UPDATE') as can_update,
 has_table_privilege(current_user,'tre_dw.fact_sale','DELETE') as can_delete,
 has_schema_privilege(current_user,'tre_dw','CREATE') as can_create
 FROM tre_dw.dashboard_sales;
ROLLBACK;
