CREATE TABLE IF NOT EXISTS task_logs (
    id              TEXT PRIMARY KEY DEFAULT generate_token(),
    user_id         TEXT,
    task_type       task_type NOT NULL DEFAULT 'N/A'::task_type,
    ip              TEXT,

    exec_start      TIMESTAMP NOT NULL DEFAULT NOW() AT TIME ZONE 'UTC',
    exec_finish      TIMESTAMP,
    task_status     task_status,

    CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS retrieval_logs (
    task_id         TEXT NOT NULL,
    region          TEXT,
    num_prices      INTEGER,
    num_az          INTEGER,
    num_it          INTEGER,
    start_time      TIMESTAMP NOT NULL,
    end_time        TIMESTAMP NOT NULL,

    CONSTRAINT retrieval_logs_start_time_check CHECK (start_time <= NOW()),
    CONSTRAINT retrieval_logs_end_time_check CHECK (end_time <= NOW()),
    CONSTRAINT retrieval_logs_start_time_end_time_check CHECK (start_time <= end_time)
);

CREATE TABLE IF NOT EXISTS control_logs (
    task_id             TEXT NOT NULL,
    spot                BOOLEAN NOT NULL,
    region              TEXT NOT NULL,
    num_combinations    INTEGER,
    num_missing         INTEGER,
    num_retrieved       INTEGER,
    num_non_existent    INTEGER,
    start_time          TIMESTAMP NOT NULL,

    CONSTRAINT control_logs_start_time_check CHECK (start_time <= NOW())
);
