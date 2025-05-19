-- completamos instance_locations
INSERT INTO instance_locations (region, av_zone, instance_type, product_description)
SELECT DISTINCT region, av_zone, instance_type, product_description
FROM raw_spot_prices;

UPDATE raw_spot_prices
SET id_instance = instance_locations.id
FROM instance_locations
WHERE 
    raw_spot_prices.id_instance IS NULL AND
    raw_spot_prices.region = instance_locations.region AND
    raw_spot_prices.av_zone = instance_locations.av_zone AND
    raw_spot_prices.instance_type = instance_locations.instance_type AND
    raw_spot_prices.product_description = instance_locations.product_description;


DROP VIEW IF EXISTS spot_prices;
DROP TABLE IF EXISTS on_demand_prices;

DROP TABLE IF EXISTS spot_prices;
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


INSERT INTO spot_prices (id_instance, spot_price, price_timestamp)
SELECT id_instance, spot_price, price_timestamp AT TIME ZONE 'UTC'
FROM raw_spot_prices;


CREATE TABLE IF NOT EXISTS on_demand_prices(
    id                  SERIAL NOT NULL PRIMARY KEY,
    id_instance         INTEGER NOT NULL,
    on_demand_price     FLOAT NOT NULL,
    
    CONSTRAINT unique_on_demand_prices UNIQUE (id_instance),
    CONSTRAINT on_demand_prices_on_demand_price CHECK (on_demand_price > 0),

    FOREIGN KEY (id_instance) REFERENCES instance_locations(id)
);
CREATE INDEX IF NOT EXISTS I_id_instance_on_demand_prices ON on_demand_prices (id_instance);

-- populate on_demand_prices


-- REFRESH MATERIALIZED VIEW CONCURRENTLY prices;
CREATE MATERIALIZED VIEW IF NOT EXISTS prices AS
SELECT 
    il.id AS id_instance,
    il.region,
    il.av_zone,
    il.instance_type,
    il.product_description,
    sp.spot_price,
    sp.price_timestamp AS spot_price_timestamp,
    sp.id AS id_spot_price,
    odp.on_demand_price,
    er.id AS id_eviction_risk,
    er.eviction_risk,
FROM 
    instance_locations il
LEFT JOIN 
    spot_prices sp ON il.id = sp.id_instance
LEFT JOIN 
    on_demand_prices odp ON il.id = odp.id_instance
LEFT JOIN 
    (
        SELECT id, id_instance, eviction_risk
        FROM (
            SELECT id_instance, eviction_risk,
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

CREATE UNIQUE INDEX IF NOT EXISTS I_id_spot_eviction_prices ON prices (id_spot_price, id_eviction_risk);  -- Unique index to perform REFRESH VIEW CONCURRENTLY
CREATE INDEX IF NOT EXISTS I_region_it_pd_prices ON prices (region, instance_type, product_description);


ALTER TABLE spot_prices RENAME TO spot_prices_nonpartition;

CREATE TABLE IF NOT EXISTS spot_prices (
    id                  BIGSERIAL NOT NULL,
    id_instance         INTEGER NOT NULL,
    spot_price          FLOAT NOT NULL,
    price_timestamp     TIMESTAMPTZ NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),

    primary key (id, price_timestamp),

    CONSTRAINT uq_spot_prices_id_instance_price_timestamp UNIQUE (id_instance, price_timestamp),
    CONSTRAINT chk_spot_prices_spot_price_positive CHECK (spot_price > 0),
    CONSTRAINT chk_spot_prices_price_timestamp_current CHECK (price_timestamp <= NOW()),
	
    FOREIGN KEY (id_instance) REFERENCES instance_locations(id)
)PARTITION BY RANGE (price_timestamp);

CREATE INDEX ON spot_prices (id_instance);
CREATE INDEX ON spot_prices using BRIN (price_timestamp);

SELECT partman.create_parent( p_parent_table => 'public.spot_prices',
	p_control => 'price_timestamp',
	p_type => 'native',
	p_interval=> '1 weeks',
	p_premake => 37,
	p_start_partition := '2023-09-25');


INSERT INTO spot_prices (id_instance, spot_price, price_timestamp)
SELECT id_instance, spot_price, price_timestamp
FROM spot_prices_nonpartition;
