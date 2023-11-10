DROP VIEW IF EXISTS spot_prices;

DROP TABLE IF EXISTS retrieval_logs;
DROP TABLE IF EXISTS control_logs;
DROP TABLE IF EXISTS raw_spot_prices;
DROP TABLE IF EXISTS price_retrieval;
DROP TABLE IF EXISTS on_demand_prices;
DROP TABLE IF EXISTS missing_prices;
DROP TABLE IF EXISTS price_stats;
DROP TABLE IF EXISTS price_interval_analytics;


-- DROP TRIGGER IF EXISTS refresh_spot_prices ON price_retrieval;

DROP FUNCTION IF EXISTS check_region_constraint(TEXT) CASCADE;
DROP FUNCTION IF EXISTS check_av_zone_constraint(TEXT) CASCADE;
DROP FUNCTION IF EXISTS check_instance_type_constraint(TEXT) CASCADE;
DROP FUNCTION IF EXISTS check_product_description_constraint(TEXT) CASCADE;