INSERT INTO control_logs (
    region, total_prices, missing_prices, prop_missing, start_time, end_time, exec_time
) VALUES (%s, %s, %s, %s, %s AT TIME ZONE 'UTC', %s AT TIME ZONE 'UTC', NOW() AT TIME ZONE 'UTC');
