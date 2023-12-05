INSERT INTO users (
    email, roles
) VALUES (%s, ARRAY[%s]::role_type[]) 
ON CONFLICT (email) DO UPDATE SET roles = excluded.roles;