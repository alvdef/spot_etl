CREATE TABLE IF NOT EXISTS retrieval_logs (
    -- guardar identificador del proceso. identificador+entrada de base de datos (cualquier num autoincremental)
    -- guardar si es bajo demanda o no, si ha terminado, etc
    id              INTEGER PRIMARY KEY,
    region          TEXT NOT NULL,
    num_prices      INTEGER NOT NULL,
    num_az          INTEGER NOT NULL,
    num_it          INTEGER NOT NULL,
    start_time      TIMESTAMP NOT NULL,
    end_time        TIMESTAMP NOT NULL,

    CONSTRAINT fk_task FOREIGN KEY (id) REFERENCES task_logs(id),
    CONSTRAINT retrieval_logs_region_check CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT retrieval_logs_start_time_check CHECK (start_time <= NOW()),
    CONSTRAINT retrieval_logs_end_time_check CHECK (end_time <= NOW()),
    CONSTRAINT retrieval_logs_start_time_end_time_check CHECK (start_time <= end_time)
);

CREATE TABLE IF NOT EXISTS control_logs (
    id                  INTEGER PRIMARY KEY,
    spot                BOOLEAN NOT NULL,
    region              TEXT NOT NULL,
    num_combinations    INTEGER,
    num_missing         INTEGER,
    num_retrieved       INTEGER,
    num_non_existent    INTEGER,
    start_time          TIMESTAMP NOT NULL,

    CONSTRAINT fk_task FOREIGN KEY (id) REFERENCES task_logs(id),
    CONSTRAINT retrieval_logs_region_check CHECK (check_region_constraint(region)),  -- e.g. us-east-1
    CONSTRAINT control_logs_start_time_check CHECK (start_time <= NOW())
);

CREATE TABLE IF NOT EXISTS task_logs (
    id              INTEGER PRIMARY KEY DEFAULT nextval('task_sequence'),
    token           TEXT NOT NULL,  -- hash de 7 +id long6 + hash7
    user            TEXT NOT NULL,
    ip              TEXT NOT NULL,
    task_type       task,

    exec_start      TIMESTAMP NOT NULL,
    exec_finish     TIMESTAMP,
    status_finish   status_f
)

CREATE TYPE task AS ENUM ('retrieval', 'control', 'analytics');
CREATE TYPE status_f AS ENUM ('ok', 'warning', 'error');
