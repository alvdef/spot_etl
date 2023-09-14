-- Inserts a new row into the retrieval_logs table with the specified parameters.
-- 
-- Parameters:
--   - region: the region where the retrieval was performed (string)
--   - num_insertions: the number of insertions made during the retrieval (integer)
--   - num_new_prices: the number of new prices found during the retrieval (integer)
--   - num_av_zones: the number of availability zones checked during the retrieval (integer)
--   - num_instance_types: the number of instance types checked during the retrieval (integer)
--   - start_time: the start time of the retrieval (timestamp)
--   - end_time: the end time of the retrieval (timestamp)
--
-- Note: num_insertions, num_new_prices, num_av_zones, and num_instance_types are integers.

INSERT INTO retrieval_logs (
    region, num_insertions, num_new_prices, num_av_zones, num_instance_types, start_time, end_time
) VALUES (%s, %s, %s, %s, %s, %s, %s)
