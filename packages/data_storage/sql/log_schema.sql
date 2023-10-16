CREATE TABLE IF NOT EXISTS retrieval_logs (
    region VARCHAR(255),
    num_prices INTEGER,
    num_az INTEGER,
    num_it INTEGER,
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    exec_time TIMESTAMP,

    CONSTRAINT retrieval_logs_start_time_check CHECK (start_time <= NOW()),
    CONSTRAINT retrieval_logs_end_time_check CHECK (end_time <= NOW()),
    CONSTRAINT retrieval_logs_start_time_end_time_check CHECK (start_time <= end_time)
);
