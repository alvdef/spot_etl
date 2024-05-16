CREATE TYPE role_type AS ENUM('data', 'task', 'admin');
CREATE TYPE task_type AS ENUM ('retrieval', 'control', 'analytics');
CREATE TYPE task_status AS ENUM ('finish', 'warning', 'error', 'cancelled', 'running');
CREATE TYPE ARCH AS ENUM ('i386', 'x86_64', 'arm64', 'x86_64_mac', 'arm64_mac');

-- 
-- DROP TYPE role_type;
-- DROP TYPE task_type;
-- DROP TYPE task_status;
