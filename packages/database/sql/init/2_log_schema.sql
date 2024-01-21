CREATE TABLE IF NOT EXISTS task_logs (
    id              TEXT PRIMARY KEY DEFAULT generate_token(),
    user_id         TEXT NOT NULL,
    task_type       task_type,
    ip              TEXT NOT NULL,

    exec_start      TIMESTAMP,
    exec_finish     TIMESTAMP,
    task_status     task_status,

    CONSTRAINT fk_user FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS retrieval_logs (
    task_id         TEXT NOT NULL,
    region          TEXT NOT NULL,
    num_prices      INTEGER NOT NULL,
    num_az          INTEGER NOT NULL,
    num_it          INTEGER NOT NULL,
    start_time      TIMESTAMP NOT NULL,
    end_time        TIMESTAMP NOT NULL,

    CONSTRAINT fk_task_id FOREIGN KEY (task_id) REFERENCES task_logs(id),
    CONSTRAINT retrieval_logs_region_check CHECK (check_region_constraint(region)),  -- e.g. us-east-1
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

    CONSTRAINT fk_task_id FOREIGN KEY (task_id) REFERENCES task_logs(id),
    CONSTRAINT retrieval_logs_region_check CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT control_logs_start_time_check CHECK (start_time <= NOW())
);
