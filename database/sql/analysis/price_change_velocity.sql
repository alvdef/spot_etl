-- Price Change Velocity Analysis

-- This view analyzes how quickly prices change in each region on a per-instance basis
CREATE OR REPLACE VIEW instance_price_change_velocity AS
WITH price_changes AS (
    SELECT
        il.id AS instance_id,
        il.region,
        il.instance_type,
        sp.spot_price,
        sp.price_timestamp,
        lag(sp.spot_price) OVER (PARTITION BY il.id ORDER BY sp.price_timestamp) AS prev_price,
        EXTRACT(EPOCH FROM (sp.price_timestamp - lag(sp.price_timestamp) 
            OVER (PARTITION BY il.id ORDER BY sp.price_timestamp)))/3600 AS hours_since_last_change
    FROM 
        spot_prices sp
    JOIN 
        instance_locations il ON sp.id_instance = il.id
    WHERE
        sp.price_timestamp >= now() - interval '90 days'
),
instance_stats AS (
    SELECT
        instance_id,
        region,
        instance_type,
        count(*) AS num_changes,
        max(price_timestamp) - min(price_timestamp) AS time_span,
        avg(hours_since_last_change) AS avg_hours_between_changes,
        avg(
            CASE 
                WHEN prev_price IS NOT NULL AND prev_price != 0 
                THEN abs(spot_price - prev_price) / prev_price * 100 
                ELSE NULL 
            END
        ) AS avg_percent_change
    FROM 
        price_changes
    WHERE 
        prev_price IS NOT NULL
    GROUP BY 
        instance_id, region, instance_type
)
SELECT
    instance_id,
    region,
    instance_type,
    num_changes,
    time_span,
    avg_hours_between_changes,
    avg_percent_change,
    -- Changes per day (normalized by time span)
    CASE 
        WHEN EXTRACT(EPOCH FROM time_span) > 0 
        THEN (num_changes::float / EXTRACT(EPOCH FROM time_span) * 86400) 
        ELSE 0 
    END AS changes_per_day,
    -- Velocity score (higher means faster changes)
    CASE 
        WHEN avg_hours_between_changes IS NOT NULL AND avg_hours_between_changes > 0
        THEN (avg_percent_change / avg_hours_between_changes)
        ELSE 0
    END AS velocity_score
FROM
    instance_stats;

-- This view aggregates instance velocity to the region level
CREATE OR REPLACE VIEW region_price_change_velocity AS
WITH region_stats AS (
    SELECT
        region,
        count(DISTINCT instance_id) AS num_instances,
        avg(changes_per_day) AS avg_changes_per_day,
        -- Use percentile_cont instead of median function
        percentile_cont(0.5) WITHIN GROUP (ORDER BY changes_per_day) AS median_changes_per_day,
        stddev(changes_per_day) AS stddev_changes_per_day,
        avg(avg_percent_change) AS avg_percent_change,
        avg(velocity_score) AS avg_velocity_score,
        
        -- Percentage of instances with high change frequency (more than 5 changes per day)
        sum(CASE WHEN changes_per_day > 5 THEN 1 ELSE 0 END)::float / 
            NULLIF(count(DISTINCT instance_id), 0) * 100 AS pct_high_frequency_instances,
        
        -- Percentage of instances with high percent changes (more than 10% avg change)
        sum(CASE WHEN avg_percent_change > 10 THEN 1 ELSE 0 END)::float / 
            NULLIF(count(DISTINCT instance_id), 0) * 100 AS pct_high_change_instances
    FROM
        instance_price_change_velocity
    GROUP BY
        region
)
SELECT
    region,
    num_instances,
    avg_changes_per_day,
    median_changes_per_day,
    stddev_changes_per_day,
    avg_percent_change,
    avg_velocity_score,
    pct_high_frequency_instances,
    pct_high_change_instances,
    
    -- Categorize regions by change velocity
    CASE
        WHEN avg_changes_per_day > 4 OR pct_high_frequency_instances > 30 THEN 'high_velocity'
        WHEN avg_changes_per_day > 2 OR pct_high_frequency_instances > 15 THEN 'medium_velocity'
        ELSE 'stable'
    END AS change_velocity_category,
    
    -- Categorize regions by price change magnitude
    CASE
        WHEN avg_percent_change > 8 OR pct_high_change_instances > 20 THEN 'high_magnitude'
        WHEN avg_percent_change > 4 OR pct_high_change_instances > 10 THEN 'medium_magnitude'
        ELSE 'low_magnitude'
    END AS change_magnitude_category,
    
    -- Rank regions by velocity (1 = fastest changing)
    rank() OVER (ORDER BY avg_changes_per_day DESC) AS velocity_rank
FROM
    region_stats
ORDER BY
    avg_changes_per_day DESC;

-- This view provides simplified metrics for comparing regions directly
CREATE OR REPLACE VIEW region_price_stability_comparison AS
SELECT
    region,
    avg_changes_per_day,
    avg_percent_change,
    change_velocity_category,
    change_magnitude_category,
    
    -- Combined stability score (lower is more stable)
    (rank() OVER (ORDER BY avg_changes_per_day DESC) + 
     rank() OVER (ORDER BY avg_percent_change DESC)) / 2.0 AS stability_rank
FROM
    region_price_change_velocity
ORDER BY
    stability_rank;
