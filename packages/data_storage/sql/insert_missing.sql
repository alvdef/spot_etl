-- INSERT INTO spot_prices (
--     region, av_zone, instance_type, product_description, spot_price, price_timestamp, retrieval_timestamp
-- ) VALUES (%s, %s, %s, %s, %s)
SELECT spot_price, price_timestamp
FROM spot_prices
WHERE 
    region = %s AND
    av_zone = %s AND
    instance_type = %s AND
    product_description = %s AND
    price_timestamp <= %s
ORDER BY price_timestamp DESC
LIMIT 1
