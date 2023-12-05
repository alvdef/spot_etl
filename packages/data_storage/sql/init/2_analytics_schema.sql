CREATE TABLE IF NOT EXISTS price_stats (
    region TEXT,
    instance_type TEXT,
    product_description TEXT,
    num_prices INTEGER,
    spot_discount FLOAT,
    min FLOAT CHECK (min >= 0),
    max FLOAT CHECK (max >= 0),
    mean FLOAT CHECK (mean >= 0),
    median FLOAT CHECK (median >= 0),
    q1 FLOAT CHECK (q1 >= 0),
    q3 FLOAT CHECK (q3 >= 0),
    d1 FLOAT CHECK (d1 >= 0),
    d2 FLOAT CHECK (d2 >= 0),
    d3 FLOAT CHECK (d3 >= 0),
    d4 FLOAT CHECK (d4 >= 0),
    d5 FLOAT CHECK (d5 >= 0),
    d6 FLOAT CHECK (d6 >= 0),
    d7 FLOAT CHECK (d7 >= 0),
    d8 FLOAT CHECK (d8 >= 0),
    d9 FLOAT CHECK (d9 >= 0),
    start_time TIMESTAMP,
    end_time TIMESTAMP,

    CONSTRAINT price_stats_region_check CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT price_stats_instance_type_check CHECK (check_instance_type_constraint(instance_type)), 
    CONSTRAINT price_stats_product_description_check CHECK (check_product_description_constraint(product_description)),  -- e.g. Linux/UNIX, windows
    CONSTRAINT price_stats_start_time_check CHECK (start_time <= NOW()),
    CONSTRAINT price_stats_end_time_check CHECK (end_time <= NOW()),
    CONSTRAINT price_stats_start_time_end_time_check CHECK (start_time <= end_time)
);

CREATE TABLE IF NOT EXISTS price_interval_analytics (
    region          TEXT NOT NULL,
    av_zone         TEXT NOT NULL,
    instance_type   TEXT NOT NULL,
    product_description TEXT NOT NULL,
    num_variations  INTEGER NOT NULL,
    min_time        FLOAT NOT NULL,
    max_time        FLOAT NOT NULL,
    mean_time       FLOAT NOT NULL,
    start_time      TIMESTAMP NOT NULL,
    end_time        TIMESTAMP NOT NULL,

    CONSTRAINT price_interval_analytics_region_check CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT price_interval_analytics_av_zone_check CHECK (check_av_zone_constraint(av_zone)),  -- e.g. us-east-1a
    CONSTRAINT price_interval_analytics_instance_type_check CHECK (check_instance_type_constraint(instance_type)),
    CONSTRAINT price_interval_analytics_product_description_check CHECK (check_product_description_constraint(product_description)),  -- e.g. Linux/UNIX, windows
    CONSTRAINT price_interval_analytics_min_time_check CHECK (min_time >= 0),
    CONSTRAINT price_interval_analytics_max_time_check CHECK (max_time >= 0),
    CONSTRAINT price_interval_analytics_mean_time_check CHECK (mean_time >= 0),
    CONSTRAINT price_interval_analytics_start_time_check CHECK (start_time <= NOW()),
    CONSTRAINT price_interval_analytics_end_time_check CHECK (end_time <= NOW()),
    CONSTRAINT price_interval_analytics_start_time_end_time_check CHECK (start_time <= end_time)
);