INSERT INTO missing_prices (spot, region, av_zone, instance_type, product_description, retrieval_timestamp)
VALUES (TRUE, %s, %s, %s, %s, %s AT TIME ZONE 'UTC');