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


CREATE MATERIALIZED VIEW IF NOT EXISTS region_av_zone AS
SELECT DISTINCT region, av_zone
FROM instance_locations;
CREATE UNIQUE INDEX I_region_av_zone ON region_av_zone (region, av_zone);


-- not fk from instance_locations because insertions are done in instance_locations first
CREATE TABLE IF NOT EXISTS instance_details (
    instance_type        TEXT NOT NULL PRIMARY KEY, 
    vcpu                 INTEGER,
    memory               FLOAT,
    mem_per_vcpu         FLOAT,
    architectures        TEXT[],
    single_core          FLOAT,
    multi_core           FLOAT
);


CREATE TABLE IF NOT EXISTS spot_prices (
    id                  BIGSERIAL NOT NULL,
    id_instance         INTEGER NOT NULL,
    spot_price          FLOAT NOT NULL,
    price_timestamp     TIMESTAMPTZ NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),

    PRIMARY KEY (id, price_timestamp),

    CONSTRAINT uq_spot_prices_id_instance_price_timestamp UNIQUE (id_instance, price_timestamp),
    CONSTRAINT chk_spot_prices_spot_price_positive CHECK (spot_price > 0),
    CONSTRAINT chk_spot_prices_price_timestamp_current CHECK (price_timestamp <= NOW()),
	
    FOREIGN KEY (id_instance) REFERENCES instance_locations(id)
) PARTITION BY RANGE (price_timestamp);
CREATE INDEX ON spot_prices (id_instance);
CREATE INDEX ON spot_prices using BRIN (price_timestamp);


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
    id                   BIGSERIAL NOT NULL,
    id_instance          INTEGER NOT NULL,
    eviction_risk        INTEGER NOT NULL,
    risk_timestamp       TIMESTAMP NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),

    PRIMARY KEY (id, risk_timestamp),
    
    CONSTRAINT uq_eviction_risk UNIQUE (id_instance, risk_timestamp),
    CONSTRAINT chk_eviction_risk_le_4 CHECK (eviction_risk <= 4),
    CONSTRAINT chk_eviction_risk_risk_timestamp_current CHECK (risk_timestamp <= NOW()),

    FOREIGN KEY (id_instance) REFERENCES instance_locations(id)
) PARTITION BY RANGE (risk_timestamp);
CREATE INDEX ON eviction_risk (id_instance);
CREATE INDEX ON eviction_risk using BRIN (risk_timestamp);


CREATE VIEW price AS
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
    sp.price_timestamp,
    odp.on_demand_price,
    er.eviction_risk
FROM 
    instance_locations il
JOIN
    instance_details id ON il.instance_type = id.instance_type
LEFT JOIN 
    spot_prices sp ON il.id = sp.id_instance
LEFT JOIN 
    on_demand_prices odp ON il.id = odp.id_instance
LEFT JOIN LATERAL (
    SELECT er.eviction_risk
    FROM eviction_risk er
    WHERE er.id_instance = il.id
      AND er.risk_timestamp <= sp.price_timestamp
    ORDER BY er.risk_timestamp DESC
    LIMIT 1
) er ON true;


CREATE OR REPLACE VIEW aws_instance_info AS
SELECT
    instance_type,
    instance_family,
    generation,
    modifiers,
    -- Processor
    modifiers ~ 'a' AS amd,
    modifiers ~ 'g' AS graviton,
    modifiers ~ 'i' AS intel,
    -- Additional capabilities
    modifiers ~ 'b' AS block_storage_opt,
    modifiers ~ 'd' AS instance_store_volumes,
    modifiers ~ 'e' AS extra_storage_memory,
    modifiers ~ 'flex' AS flex_instance,
    modifiers ~ 'n' AS network_ebs_opt,
    modifiers ~ 'q' AS qualcomm_inference_opt,
    modifiers ~ 'z' AS high_frequency,
    size,
    is_metal
FROM (
    SELECT
        instance_type,
        -- Instance family (letters until first digit)
        regexp_replace(instance_type, '^([a-z]+)[0-9].*$', '\1') AS instance_family,
        -- Generation
        regexp_replace(instance_type, '^[a-z]+([0-9]+).*$', '\1')::integer AS generation,
        -- Extract modifier section (between generation number and dot/end)
	    regexp_replace(instance_type, '^[a-z]+[0-9]+([a-z]*).*$', '\1') AS modifiers,
        -- Size
        regexp_replace(instance_type, '^[a-z]+[0-9]+[a-z]*\.?(-?flex)?(.*)$', '\2') AS size,
        -- Metal / No metal
        instance_type ~ 'metal' AS is_metal
    FROM instance_details
) subquery;


CREATE MATERIALIZED VIEW IF NOT EXISTS latest_spot_prices AS 
SELECT DISTINCT ON (id_instance) id_instance,
    spot_price,
    price_timestamp
   FROM spot_prices sp
  WHERE price_timestamp >= (now() - '30 days'::interval) AND price_timestamp <= now()
  ORDER BY id_instance, price_timestamp DESC;

CREATE OR REPLACE VIEW last_price_no_av_zone
AS SELECT il.region,
    il.instance_type,
    il.product_description,
    avg(lsp.spot_price) AS avg_spot_price,
    max(id.vcpu) AS vcpu,
    max(id.mem_per_vcpu) AS mem_per_vcpu,
    max(id.memory) AS memory,
    max(id.single_core) AS single_core,
    max(id.multi_core) AS multi_core
   FROM instance_locations il
     LEFT JOIN instance_details id ON il.instance_type = id.instance_type
     LEFT JOIN latest_spot_prices lsp ON il.id = lsp.id_instance
  GROUP BY il.region, il.instance_type, il.product_description
  