CREATE TABLE IF NOT EXISTS retrieval_logs (
    region VARCHAR(255),
    num_insertions INTEGER,
    num_new_prices INTEGER,
    num_av_zones INTEGER,
    num_instance_types INTEGER,
    start_time TIMESTAMP,
    end_time TIMESTAMP,

    CONSTRAINT retrieval_logs_start_time_check CHECK (start_time <= NOW()),
    CONSTRAINT retrieval_logs_end_time_check CHECK (end_time <= NOW()),
    CONSTRAINT retrieval_logs_start_time_end_time_check CHECK (start_time <= end_time)
);
