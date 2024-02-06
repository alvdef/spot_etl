CREATE TYPE role_type AS ENUM('data', 'task');
CREATE TYPE task_type AS ENUM ('retrieval', 'control', 'analytics');
CREATE TYPE task_status AS ENUM ('finished', 'warning', 'error', 'cancelled', 'running');
-- 
-- DROP TYPE role_type;
-- DROP TYPE task_type;
-- DROP TYPE task_status;
