CREATE TABLE IF NOT EXISTS users (
    id          TEXT PRIMARY KEY DEFAULT generate_token(),   -- id for the system. used as foreign key in other tables
    email       TEXT NOT NULL UNIQUE,   -- email is used as login
    password    TEXT,   -- password is hashed
    roles       role_type[] NOT NULL DEFAULT ARRAY['data']::role_type[],
    active      BOOLEAN NOT NULL DEFAULT FALSE
);
