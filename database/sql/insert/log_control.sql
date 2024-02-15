INSERT INTO control_logs (
    task_id, spot, region, num_combinations, num_missing, num_retrieved, num_non_existent, start_time
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s AT TIME ZONE 'UTC');

UPDATE task_logs
SET 
    exec_finish = NOW() AT TIME ZONE 'UTC',
    task_status = 'finish'::task_status
WHERE id = %s;
