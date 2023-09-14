CREATE TABLE IF NOT EXISTS price_stats (
    region VARCHAR(255),
    instance_type VARCHAR(255),
    prod_desc VARCHAR(255),
    num_prices INTEGER,
    on_demand_spot FLOAT CHECK (on_demand_spot > 0),
    min FLOAT CHECK (min > 0),
    max FLOAT CHECK (max > 0),
    mean FLOAT CHECK (mean > 0),
    median FLOAT CHECK (median > 0),
    q1 FLOAT CHECK (q1 > 0),
    q3 FLOAT CHECK (q3 > 0),
    d1 FLOAT CHECK (d1 > 0),
    d2 FLOAT CHECK (d2 > 0),
    d3 FLOAT CHECK (d3 > 0),
    d4 FLOAT CHECK (d4 > 0),
    d5 FLOAT CHECK (d5 > 0),
    d6 FLOAT CHECK (d6 > 0),
    d7 FLOAT CHECK (d7 > 0),
    d8 FLOAT CHECK (d8 > 0),
    d9 FLOAT CHECK (d9 > 0),
    d10 FLOAT CHECK (d10 > 0),
    start_time TIMESTAMP,
    end_time TIMESTAMP,

    CONSTRAINT spot_prices_region_check CHECK (region ~ '^[a-zA-Z]{2}-[a-zA-Z]+-[0-9]+$'),  -- e.g. us-east-1
    CONSTRAINT spot_prices_instance_type_check CHECK (instance_type ~ '^[a-zA-Z]\d+[a-zA-Z]{1,2}\.[a-zA-Z0-9]+$'), -- una letra mayúscula o minúscula, seguida de un dígito, seguida de una o dos letras mayúsculas o minúsculas, seguida de un punto, seguida de una o más letras mayúsculas, minúsculas o dígitos. e.g. m5.large
    CONSTRAINT spot_prices_product_description_check CHECK (product_description ~ '^[a-zA-Z]+[/-]?[a-zA-Z]*$'),  -- e.g. Linux/UNIX, windows
    CONSTRAINT retrieval_logs_start_time_check CHECK (start_time <= NOW()),
    CONSTRAINT retrieval_logs_end_time_check CHECK (end_time <= NOW()),
    CONSTRAINT retrieval_logs_start_time_end_time_check CHECK (start_time <= end_time)
);
