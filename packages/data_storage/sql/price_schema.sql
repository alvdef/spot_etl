CREATE TABLE IF NOT EXISTS spot_prices (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    region VARCHAR(255) NOT NULL,
    av_zone VARCHAR(1) NOT NULL,
    instance_type VARCHAR(255) NOT NULL,
    product_description VARCHAR(255) NOT NULL,
    spot_price DECIMAL(4, 6) NOT NULL,
    price_timestamp TIMESTAMP NOT NULL,
    retrieval_timestamp TIMESTAMP NOT NULL,
    
    CONSTRAINT spot_prices_region_check CHECK (region ~ '^[a-zA-Z]{2}-[a-zA-Z]+-[0-9]+$'),  -- e.g. us-east-1
    CONSTRAINT spot_prices_av_zone_check CHECK (av_zone ~ '[a-zA-Z]'),  -- a single letter (e.g. a)
    CONSTRAINT spot_prices_instance_type_check CHECK (instance_type ~ '^[a-zA-Z]\d+[a-zA-Z]{1,2}\.[a-zA-Z0-9]+$'), -- una letra mayúscula o minúscula, seguida de un dígito, seguida de una o dos letras mayúsculas o minúsculas, seguida de un punto, seguida de una o más letras mayúsculas, minúsculas o dígitos. e.g. m5.large
    CONSTRAINT spot_prices_product_description_check CHECK (product_description ~ '^[a-zA-Z]+[/-]?[a-zA-Z]*$'),  -- e.g. Linux/UNIX, windows
    CONSTRAINT spot_prices_spot_price_check CHECK (spot_price > 0),
    CONSTRAINT spot_prices_price_timestamp_check CHECK (price_timestamp <= NOW()),
    CONSTRAINT spot_prices_retrieval_timestamp_check CHECK (retrieval_timestamp <= NOW()),
    CONSTRAINT spot_prices_price_timestamp_retrieval_timestamp_check CHECK (price_timestamp <= retrieval_timestamp)
);
