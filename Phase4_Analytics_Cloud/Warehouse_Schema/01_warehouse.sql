BEGIN;
CREATE SCHEMA tre_dw;
CREATE TABLE tre_dw.dim_date (
    date_key date PRIMARY KEY,
    month_start date NOT NULL,
    quarter_number smallint NOT NULL CHECK (quarter_number BETWEEN 1 AND 4),
    calendar_year smallint NOT NULL
);
CREATE TABLE tre_dw.dim_property (
    property_id bigint PRIMARY KEY,
    municipality text NOT NULL,
    property_type text NOT NULL,
    ev_charger boolean
);
CREATE TABLE tre_dw.dim_agent (
    agent_id bigint PRIMARY KEY,
    is_active_at_load boolean NOT NULL
);
CREATE TABLE tre_dw.fact_sale (
    sale_id bigint PRIMARY KEY,
    date_key date NOT NULL REFERENCES tre_dw.dim_date,
    property_id bigint NOT NULL REFERENCES tre_dw.dim_property,
    agent_id bigint NOT NULL REFERENCES tre_dw.dim_agent,
    listing_id bigint NOT NULL,
    asking_price_cad numeric(12,2) NOT NULL CHECK (asking_price_cad > 0),
    sale_price_cad numeric(12,2) NOT NULL CHECK (sale_price_cad > 0)
);
COMMENT ON TABLE tre_dw.fact_sale IS 'One row per completed source sale_id. Monetary values are CAD. Agent is the listing agent.';
CREATE VIEW tre_dw.dashboard_sales AS
SELECT f.sale_id, d.date_key AS completed_on, d.month_start, p.municipality,
       p.property_type, p.ev_charger, f.asking_price_cad, f.sale_price_cad
FROM tre_dw.fact_sale f
JOIN tre_dw.dim_date d USING (date_key)
JOIN tre_dw.dim_property p USING (property_id);
COMMIT;
