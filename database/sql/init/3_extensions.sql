-- IN "postgres" DATABASE
-- 1. Create extension pg_cron in postgres database
-- 2. Create a job in cron.job table to refresh the materialized views
-- 3. Update the database column in cron.job table to 'spot'
SELECT cron.schedule(
  'region_av_zone',
  '0 0 * * *',
  $CRON$ REFRESH MATERIALIZED VIEW region_av_zone; $CRON$
);
SELECT cron.schedule(
  'latest_spot_prices',
  '20 * * * *',
  $CRON$ REFRESH MATERIALIZED VIEW CONCURRENTLY latest_spot_prices; $CRON$
);
UPDATE cron.job SET database = 'spot' WHERE jobid = 1;
-- SELECT cron.unschedule('prices');


-- IN "spot" DATABASE
CREATE SCHEMA partman;
CREATE EXTENSION pg_partman SCHEMA partman;

SELECT partman.create_parent( p_parent_table => 'public.spot_prices',
	p_control => 'price_timestamp',
	p_interval=> '1 weeks',
	p_premake => 37,
	p_start_partition := '2023-09-25');


SELECT partman.create_parent( p_parent_table => 'public.eviction_risk',
	p_control => 'risk_timestamp',
	p_interval=> '1 months',
	p_start_partition := '2024-02-1');
