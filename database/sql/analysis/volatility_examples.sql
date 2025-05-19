-- Example queries using price change velocity views

-- Get most unstable regions (highest velocity and magnitude of changes)
SELECT 
    region,
    avg_changes_per_day,
    avg_percent_change,
    change_velocity_category,
    change_magnitude_category
FROM region_price_change_velocity
WHERE change_velocity_category = 'high_velocity'
   OR change_magnitude_category = 'high_magnitude'
ORDER BY avg_changes_per_day DESC;

-- Get most stable regions (low velocity and magnitude)
SELECT 
    region,
    avg_changes_per_day,
    avg_percent_change,
    pct_high_frequency_instances,
    pct_high_change_instances
FROM region_price_change_velocity
WHERE change_velocity_category = 'stable'
   AND change_magnitude_category = 'low_magnitude'
ORDER BY avg_changes_per_day ASC;

-- Find fastest changing instance types per region
SELECT 
    region,
    instance_type,
    changes_per_day,
    avg_percent_change,
    velocity_score
FROM instance_price_change_velocity
WHERE (region, velocity_score) IN (
    SELECT 
        region,
        MAX(velocity_score)
    FROM instance_price_change_velocity
    GROUP BY region
)
ORDER BY velocity_score DESC;

-- Analyze regions by stability rank
SELECT 
    region,
    avg_changes_per_day,
    avg_percent_change,
    change_velocity_category,
    change_magnitude_category,
    stability_rank
FROM region_price_stability_comparison
ORDER BY stability_rank;

-- Compare instance types within high velocity regions
SELECT 
    ipcv.region,
    ipcv.instance_type,
    ipcv.changes_per_day,
    ipcv.avg_percent_change,
    ipcv.velocity_score
FROM instance_price_change_velocity ipcv
JOIN region_price_change_velocity rpcv ON ipcv.region = rpcv.region
WHERE rpcv.change_velocity_category = 'high_velocity'
ORDER BY ipcv.velocity_score DESC;

-- Distribution of change frequency by region
SELECT *
FROM region_price_change_velocity;


SELECT *
FROM region_price_stability_comparison;

