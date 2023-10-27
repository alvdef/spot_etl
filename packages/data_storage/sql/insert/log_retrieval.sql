INSERT INTO retrieval_logs (
    region, num_prices, num_az, num_it, start_time, end_time, exec_time
) VALUES (%s, %s, %s, %s, %s AT TIME ZONE 'UTC', %s AT TIME ZONE 'UTC', NOW() AT TIME ZONE 'UTC');
