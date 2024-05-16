--------------SCHEMAS----------------
CREATE TABLE IF NOT EXISTS instance_locations (
    id                  SERIAL NOT NULL PRIMARY KEY,
    region              TEXT NOT NULL,
    av_zone             TEXT NOT NULL,
    instance_type       TEXT NOT NULL,
    product_description TEXT NOT NULL,

    CONSTRAINT unique_instances UNIQUE (region, av_zone, instance_type, product_description)
);
CREATE INDEX IF NOT EXISTS I_reg_it_pd_instance_locations ON instance_locations (region, instance_type, product_description);

CREATE TABLE IF NOT EXISTS instance_details (
    instance_type        TEXT NOT NULL PRIMARY KEY,
    vcpu                 INTEGER,
    memory               FLOAT,
    mem_per_vcpu         FLOAT,
    architectures        TEXT[]
);

CREATE TABLE IF NOT EXISTS spot_prices (
    id                  BIGSERIAL NOT NULL PRIMARY KEY,
    id_instance         INTEGER NOT NULL,
    spot_price          FLOAT NOT NULL,
    price_timestamp     TIMESTAMP NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),
    
    CONSTRAINT unique_spot_prices UNIQUE (id_instance, price_timestamp),
    CONSTRAINT raw_spot_prices_spot_price CHECK (spot_price > 0),
    CONSTRAINT raw_spot_prices_price_timestamp CHECK (price_timestamp <= NOW()),

    FOREIGN KEY (id_instance) REFERENCES instance_locations(id)
);
CREATE INDEX IF NOT EXISTS I_id_instance_spot_prices ON spot_prices (id_instance);
CREATE INDEX IF NOT EXISTS I_price_timestamp_spot_prices ON spot_prices (price_timestamp);


CREATE TABLE IF NOT EXISTS on_demand_prices(
    id                  SERIAL NOT NULL PRIMARY KEY,
    id_instance         INTEGER NOT NULL,
    on_demand_price     FLOAT NOT NULL,
    
    CONSTRAINT unique_on_demand_prices UNIQUE (id_instance),
    CONSTRAINT on_demand_prices_on_demand_price CHECK (on_demand_price > 0),

    FOREIGN KEY (id_instance) REFERENCES instance_locations(id)
);
CREATE INDEX IF NOT EXISTS I_id_instance_on_demand_prices ON on_demand_prices (id_instance);


CREATE TABLE IF NOT EXISTS eviction_risk (
    id                   BIGSERIAL NOT NULL PRIMARY KEY,
    id_instance          INTEGER NOT NULL,
    eviction_risk        INTEGER NOT NULL,
    risk_timestamp       TIMESTAMP NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),

    CONSTRAINT unique_eviction_risk UNIQUE (id_instance, risk_timestamp),
    CONSTRAINT eviction_risk_constraint CHECK (eviction_risk <= 4),
    CONSTRAINT risk_timestamp_constraint CHECK (risk_timestamp <= NOW()),

    FOREIGN KEY (id_instance) REFERENCES instance_locations(id)
);
CREATE INDEX IF NOT EXISTS I_id_instance_eviction_risk ON eviction_risk (id_instance);
CREATE INDEX IF NOT EXISTS I_risk_timestamp_eviction_risk ON eviction_risk (risk_timestamp);


-- REFRESH MATERIALIZED VIEW CONCURRENTLY prices;
CREATE MATERIALIZED VIEW IF NOT EXISTS price AS
SELECT 
    il.id AS id_instance,
    il.region,
    il.av_zone,
    il.instance_type,
    il.product_description,
    id.vcpu,
    id.memory,
    id.mem_per_vcpu,
    id.architectures,
    sp.spot_price,
    sp.price_timestamp AS spot_price_timestamp,
    sp.id AS id_spot_price,
    odp.on_demand_price,
    er.id AS id_eviction_risk,
    er.eviction_risk
FROM 
    instance_locations il
JOIN
    instance_details id ON il.instance_type = id.instance_type
LEFT JOIN 
    spot_prices sp ON il.id = sp.id_instance
LEFT JOIN 
    on_demand_prices odp ON il.id = odp.id_instance
LEFT JOIN 
    (
        SELECT id, id_instance, eviction_risk
        FROM (
            SELECT id, id_instance, eviction_risk,
                   ROW_NUMBER() OVER (PARTITION BY id_instance ORDER BY risk_timestamp DESC) as rn
            FROM eviction_risk
            WHERE risk_timestamp <= (
                SELECT MAX(price_timestamp) 
                FROM spot_prices 
                WHERE id_instance = eviction_risk.id_instance
                )
        ) tmp
        WHERE rn = 1
    ) er ON il.id = er.id_instance;
CREATE UNIQUE INDEX I_id_spot_eviction_prices ON prices (id_spot_price, id_eviction_risk);  -- Unique index to perform REFRESH VIEW CONCURRENTLY
CREATE INDEX IF NOT EXISTS I_reg_it_pd_prices ON prices (region, instance_type, product_description);
CREATE INDEX IF NOT EXISTS I_spot_timestamp_prices ON prices (spot_price_timestamp);
-- CREATE INDEX IF NOT EXISTS I_id_instance_prices ON prices (id_instance);

-- REFRESH MATERIALIZED VIEW CONCURRENTLY prices;
CREATE MATERIALIZED VIEW IF NOT EXISTS prices AS
SELECT 
    il.id AS id_instance,
    il.region,
    il.av_zone,
    il.instance_type,
    il.product_description,
    id.vcpu,
    id.memory,
    id.mem_per_vcpu,
    id.architectures,
    sp.spot_price,
    sp.price_timestamp AS spot_price_timestamp,
    sp.id AS id_spot_price,
    odp.on_demand_price,
    er.id AS id_eviction_risk,
    er.eviction_risk
FROM 
    instance_locations il
JOIN
    instance_details id ON il.instance_type = id.instance_type
LEFT JOIN 
    (
        SELECT id, id_instance, eviction_risk
        FROM (
            SELECT *, 
                ROW_NUMBER() OVER (PARTITION BY id_instance ORDER BY price_timestamp DESC) as rn
            FROM spot_price
        ) tmp
        WHERE rn = 1
    ) er ON il.id = er.id_instance;
LEFT JOIN 
    on_demand_prices odp ON il.id = odp.id_instance
LEFT JOIN 
    (
        SELECT id, id_instance, eviction_risk
        FROM (
            SELECT id, id_instance, eviction_risk,
                   ROW_NUMBER() OVER (PARTITION BY id_instance ORDER BY risk_timestamp DESC) as rn
            FROM eviction_risk
            WHERE risk_timestamp <= (
                SELECT MAX(price_timestamp) 
                FROM spot_prices 
                WHERE id_instance = eviction_risk.id_instance
                )
        ) tmp
        WHERE rn = 1
    ) er ON il.id = er.id_instance;
CREATE UNIQUE INDEX I_id_spot_eviction_prices ON prices (id_spot_price, id_eviction_risk);  -- Unique index to perform REFRESH VIEW CONCURRENTLY
CREATE INDEX IF NOT EXISTS I_reg_it_pd_prices ON prices (region, instance_type, product_description);
CREATE INDEX IF NOT EXISTS I_spot_timestamp_prices ON prices (spot_price_timestamp);
-- CREATE INDEX IF NOT EXISTS I_id_instance_prices ON prices (id_instance);


SELECT cron.schedule(
  'prices',
  '30 * * * *',
  $CRON$ REFRESH MATERIALIZED VIEW CONCURRENTLY price; $CRON$
);
SELECT * FROM cron.job;
UPDATE cron.job SET database = 'spot' WHERE jobid = 3;
-- SELECT cron.unschedule('prices');


-- REFRESH MATERIALIZED VIEW region_av_zone;
CREATE MATERIALIZED VIEW IF NOT EXISTS region_av_zone AS
SELECT DISTINCT region, av_zone
FROM spot_prices;
CREATE UNIQUE INDEX I_region_av_zone ON region_av_zone (region, av_zone);

SELECT cron.schedule(
  'region_av_zone',
  '0 0 * * *',
  $CRON$ REFRESH MATERIALIZED VIEW region_av_zone; $CRON$
);
