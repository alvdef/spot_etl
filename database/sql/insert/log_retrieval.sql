INSERT INTO retrieval_logs (
    task_id, region, num_prices, num_az, num_it, start_time, end_time
) VALUES (%s, %s, %s, %s, %s, %s AT TIME ZONE 'UTC', %s AT TIME ZONE 'UTC');

UPDATE task_logs
SET 
    exec_finish = NOW() AT TIME ZONE 'UTC',
    task_status = 'finished'::task_status
WHERE id = %s;
