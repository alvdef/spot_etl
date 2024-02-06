INSERT INTO raw_spot_prices (
    region, av_zone, instance_type, product_description, spot_price, price_timestamp
) VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (region, av_zone, instance_type, product_description, price_timestamp) DO NOTHING;