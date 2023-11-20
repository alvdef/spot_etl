DROP VIEW IF EXISTS spot_prices CASCADE;

DROP TABLE IF EXISTS retrieval_logs CASCADE;
DROP TABLE IF EXISTS control_logs CASCADE;
DROP TABLE IF EXISTS raw_spot_prices CASCADE;
DROP TABLE IF EXISTS price_retrieval CASCADE;
DROP TABLE IF EXISTS on_demand_prices CASCADE;
DROP TABLE IF EXISTS price_stats CASCADE;
DROP TABLE IF EXISTS price_interval_analytics CASCADE;
DROP TABLE IF EXISTS missing_prices CASCADE;


-- DROP TRIGGER IF EXISTS refresh_spot_prices ON price_retrieval;

DROP FUNCTION IF EXISTS check_region_constraint(TEXT) CASCADE;
DROP FUNCTION IF EXISTS check_av_zone_constraint(TEXT) CASCADE;
DROP FUNCTION IF EXISTS check_instance_type_constraint(TEXT) CASCADE;
DROP FUNCTION IF EXISTS check_product_description_constraint(TEXT) CASCADE;