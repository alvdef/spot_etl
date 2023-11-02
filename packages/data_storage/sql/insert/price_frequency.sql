INSERT INTO price_interval_analytics (
    region, av_zone, instance_type, product_description, num_variations, min_time, max_time, mean_time, start_time, end_time
) VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
);
