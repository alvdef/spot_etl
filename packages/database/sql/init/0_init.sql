CREATE OR REPLACE FUNCTION check_region_constraint(_region TEXT) RETURNS BOOLEAN AS $$
BEGIN
    -- IF _region !~ '[a-zA-Z]{2}-[a-zA-Z]+-[0-9]+' THEN
    --     RAISE EXCEPTION 'Invalid region';
    -- END IF;
    
    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION check_av_zone_constraint(_av_zone TEXT) RETURNS BOOLEAN AS $$
BEGIN
    IF LENGTH(_av_zone) <> 1 OR _av_zone !~ '^[a-zA-Z]' THEN
        RAISE EXCEPTION 'Invalid av_zone';
    END IF;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;


CREATE OR REPLACE FUNCTION check_instance_type_constraint(_instance_type TEXT) RETURNS BOOLEAN AS $$
BEGIN
    IF _instance_type !~ '[a-z][0-9]+[a-z-]*\.[0-9]*[a-z]+' THEN
        RAISE EXCEPTION 'Invalid instance_type';
    END IF;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION check_product_description_constraint(_product_description TEXT) RETURNS BOOLEAN AS $$
BEGIN
    IF _product_description !~ '[a-zA-Z]+[/-]?[a-zA-Z]*' THEN
        RAISE EXCEPTION 'Invalid product_description';
    END IF;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

-- token generation
CREATE SEQUENCE IF NOT EXISTS token_counter_seq;
CREATE TABLE IF NOT EXISTS tokens (
    token      TEXT PRIMARY KEY
);

CREATE OR REPLACE FUNCTION generate_token() RETURNS TEXT AS $$
DECLARE
    sys_ticks TEXT;
    counter TEXT;
    generated_token TEXT;
BEGIN
    LOOP
        SELECT clock_timestamp() INTO sys_ticks;
        SELECT nextval('token_counter_seq') INTO counter;
        SELECT md5(sys_ticks) || lpad(to_hex(counter::integer), 8, '0') INTO generated_token;

        -- Exit loop if token does not already exist
        IF NOT EXISTS (SELECT 1 FROM tokens WHERE token = generated_token) THEN
            EXIT;
        END IF;
    END LOOP;

    INSERT INTO tokens (token) VALUES (generated_token);
    RETURN generated_token;
END;
$$ LANGUAGE plpgsql;