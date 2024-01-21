INSERT INTO price_stats (
    region, instance_type, product_description, num_prices, spot_discount, min, max, mean, median, q1, q3, d1, d2, d3, d4, d5, d6, d7, d8, d9, start_time, end_time
) VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
);
