INSERT INTO control_logs (
    spot, region, num_combinations, num_missing, num_retrieved, num_non_existent, start_time, exec_time
) VALUES (%s, %s, %s, %s, %s, %s, %s AT TIME ZONE 'UTC', NOW() AT TIME ZONE 'UTC');
