--------------SCHEMAS----------------
CREATE TABLE IF NOT EXISTS raw_spot_prices (
    id                  SERIAL NOT NULL PRIMARY KEY,
    region              TEXT NOT NULL,
    av_zone             TEXT NOT NULL,
    instance_type       TEXT NOT NULL,
    product_description TEXT NOT NULL,
    spot_price          FLOAT NOT NULL,
    price_timestamp     TIMESTAMP NOT NULL,
    
    CONSTRAINT unique_raw_spot_prices UNIQUE (region, av_zone, instance_type, product_description, price_timestamp),
    CONSTRAINT raw_spot_prices_region CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT raw_spot_prices_av_zone CHECK (check_av_zone_constraint(av_zone)),  -- a single letter (e.g. a)
    CONSTRAINT raw_spot_prices_instance_type CHECK (check_instance_type_constraint(instance_type)), 
    CONSTRAINT raw_spot_prices_product_description CHECK (check_product_description_constraint(product_description)),  -- e.g. Linux/UNIX, windows
    CONSTRAINT raw_spot_prices_spot_price CHECK (spot_price > 0),
    CONSTRAINT raw_spot_prices_price_timestamp CHECK (price_timestamp <= NOW())
);

CREATE TABLE IF NOT EXISTS price_retrieval (
    price_id            INT NOT NULL,  
    retrieval_timestamp TIMESTAMP NOT NULL DEFAULT (CURRENT_TIMESTAMP AT TIME ZONE 'UTC'),

    CONSTRAINT unique_price_retrieval UNIQUE (price_id, retrieval_timestamp),
    CONSTRAINT spot_prices_retrieval_timestamp CHECK (retrieval_timestamp <= NOW())
);

CREATE OR REPLACE VIEW spot_prices AS
SELECT
    rsp.id,
    rsp.region,
    rsp.av_zone,
    rsp.instance_type,
    rsp.product_description,
    rsp.spot_price,
    rsp.price_timestamp,
    pr.retrieval_timestamp
FROM
    price_retrieval pr
JOIN
    raw_spot_prices rsp ON pr.price_id = rsp.id;


CREATE TABLE IF NOT EXISTS on_demand_prices(
    region              TEXT NOT NULL,
    instance_type       TEXT NOT NULL,
    product_description TEXT NOT NULL,
    on_demand_price     FLOAT,
    
    CONSTRAINT unique_on_demand_prices UNIQUE (region, instance_type, product_description),
    CONSTRAINT on_demand_prices_region CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT on_demand_prices_instance_type CHECK (check_instance_type_constraint(instance_type)), 
    CONSTRAINT on_demand_prices_product_description CHECK (check_product_description_constraint(product_description)),  -- e.g. Linux/UNIX, windows
    CONSTRAINT on_demand_prices_on_demand_price CHECK (on_demand_price >= 0)
);

CREATE TABLE IF NOT EXISTS missing_prices (
    spot                BOOLEAN NOT NULL DEFAULT TRUE,
    region              TEXT NOT NULL,      -- od & sp
    av_zone             TEXT,               -- sp
    instance_type       TEXT NOT NULL,      -- od & sp
    product_description TEXT NOT NULL,      -- od & sp
    retrieval_timestamp TIMESTAMP,          -- sp

    CONSTRAINT missing_prices_region CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT missing_prices_instance_type CHECK (check_instance_type_constraint(instance_type)),
    CONSTRAINT missing_prices_product_description CHECK (check_product_description_constraint(product_description)),  -- e.g. Linux/UNIX, windows
    CONSTRAINT missing_prices_retrieval_timestamp CHECK (retrieval_timestamp <= NOW()),
    CONSTRAINT missing_prices_spot_null CHECK (spot OR (av_zone IS NULL AND retrieval_timestamp IS NULL))
);


--------------TRIGGERS----------------
-- CREATE OR REPLACE FUNCTION refresh_spot_prices_view()
-- RETURNS TRIGGER AS $$
-- BEGIN
--     REFRESH MATERIALIZED VIEW spot_prices;
--     RETURN NEW;
-- END;
-- $$ LANGUAGE plpgsql;

-- DROP TRIGGER IF EXISTS refresh_spot_prices ON price_retrieval;
-- CREATE TRIGGER refresh_spot_prices
-- AFTER INSERT ON price_retrieval
-- FOR EACH STATEMENT
-- EXECUTE FUNCTION refresh_spot_prices_view();

--------------INDEXES----------------
CREATE INDEX IF NOT EXISTS retrieval_timestamp_index ON price_retrieval (price_id);
CREATE INDEX IF NOT EXISTS retrieval_timestamp_index ON price_retrieval (retrieval_timestamp);
CREATE INDEX IF NOT EXISTS price_timestamp_index ON raw_spot_prices (price_timestamp);