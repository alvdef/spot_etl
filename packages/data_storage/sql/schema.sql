CREATE TABLE IF NOT EXISTS spot_prices (
    id SERIAL PRIMARY KEY,
    region VARCHAR(255) NOT NULL,
    availability_zone VARCHAR(255) NOT NULL,
    instance_type VARCHAR(255) NOT NULL,
    product_description VARCHAR(255) NOT NULL,
    spot_price FLOAT NOT NULL,
    price_timestamp TIMESTAMP NOT NULL,
    retrieval_timestamp TIMESTAMP NOT NULL,
    
    CONSTRAINT spot_prices_region_check CHECK (region ~ '^[a-zA-Z]{2}-[a-zA-Z]+-[0-9]+$'),
    CONSTRAINT spot_prices_availability_zone_check CHECK (availability_zone ~ '^[a-zA-Z]{2}-[a-zA-Z]+-[0-9]+[a-zA-Z]$'),
    CONSTRAINT spot_prices_spot_price_check CHECK (spot_price > 0),
    CONSTRAINT spot_prices_price_timestamp_check CHECK (price_timestamp <= NOW()),
    CONSTRAINT spot_prices_retrieval_timestamp_check CHECK (retrieval_timestamp <= NOW())
);
