-- Region Price Volatility Analysis

-- 1. Basic volatility metrics per region
CREATE OR REPLACE VIEW region_price_volatility AS
WITH price_stats AS (
    SELECT 
        il.region,
        -- Standard deviation
        stddev(sp.spot_price) AS price_stddev,
        -- Average price
        avg(sp.spot_price) AS price_avg,
        -- Min and max prices
        min(sp.spot_price) AS price_min,
        max(sp.spot_price) AS price_max,
        -- Price range (max - min)
        max(sp.spot_price) - min(sp.spot_price) AS price_range,
        -- Count of price points
        count(*) AS price_count
    FROM 
        spot_prices sp
    JOIN 
        instance_locations il ON sp.id_instance = il.id
    WHERE
        sp.price_timestamp >= now() - interval '90 days'
    GROUP BY 
        il.region
)
SELECT 
    region,
    price_stddev,
    price_avg,
    price_min,
    price_max,
    price_range,
    -- Coefficient of variation (standardized measure of dispersion)
    price_stddev / NULLIF(price_avg, 0) AS coefficient_of_variation,
    -- Normalized price range (range divided by average)
    price_range / NULLIF(price_avg, 0) AS normalized_range,
    price_count
FROM 
    price_stats
ORDER BY 
    coefficient_of_variation DESC;

-- 2. Price change frequency by region
CREATE OR REPLACE VIEW region_price_change_frequency AS
WITH instance_counts AS (
    SELECT 
        region,
        COUNT(DISTINCT id) AS num_instance_types
    FROM 
        instance_locations
    GROUP BY 
        region
),
price_changes AS (
    SELECT
        il.region,
        sp.id_instance,
        sp.price_timestamp,
        sp.spot_price,
        lag(sp.spot_price) OVER (PARTITION BY il.region, sp.id_instance ORDER BY sp.price_timestamp) AS prev_price,
        sp.price_timestamp - lag(sp.price_timestamp) OVER (PARTITION BY il.region, sp.id_instance ORDER BY sp.price_timestamp) AS time_since_last_change
    FROM 
        spot_prices sp
    JOIN 
        instance_locations il ON sp.id_instance = il.id
    WHERE
        sp.price_timestamp >= now() - interval '90 days'
)
SELECT
    pc.region,
    -- Average number of hours between price changes
    avg(EXTRACT(EPOCH FROM time_since_last_change)/3600) AS avg_hours_between_changes,
    -- Average percentage change in price
    avg(abs(spot_price - prev_price) / NULLIF(prev_price, 0) * 100) AS avg_percent_change,
    -- Count of price changes
    count(*) AS total_changes,
    -- Count of significant changes (>5%)
    sum(CASE WHEN abs(spot_price - prev_price) / NULLIF(prev_price, 0) > 0.05 THEN 1 ELSE 0 END) AS significant_changes,
    -- Number of instance types in the region
    ic.num_instance_types,
    -- Normalized price changes per instance type (velocity of price changes)
    count(*)::float / ic.num_instance_types AS changes_per_instance
FROM 
    price_changes pc
JOIN
    instance_counts ic ON pc.region = ic.region
WHERE 
    prev_price IS NOT NULL AND prev_price != spot_price
GROUP BY 
    pc.region, ic.num_instance_types
ORDER BY 
    changes_per_instance DESC;

-- 3. Combined volatility score and classification
CREATE OR REPLACE VIEW region_volatility_classification AS
WITH combined_metrics AS (
    SELECT
        rpv.region,
        rpv.coefficient_of_variation,
        rpv.normalized_range,
        rpcf.avg_percent_change,
        rpcf.avg_hours_between_changes,
        rpcf.changes_per_instance,
        -- Create a combined volatility score (weighted average of normalized metrics)
        (
            coalesce(rpv.coefficient_of_variation / nullif(max(rpv.coefficient_of_variation) OVER (), 0), 0) * 0.3 +
            coalesce(rpv.normalized_range / nullif(max(rpv.normalized_range) OVER (), 0), 0) * 0.2 +
            coalesce(rpcf.avg_percent_change / nullif(max(rpcf.avg_percent_change) OVER (), 0), 0) * 0.2 +
            coalesce(rpcf.changes_per_instance / nullif(max(rpcf.changes_per_instance) OVER (), 0), 0) * 0.3
        ) AS volatility_score
    FROM
        region_price_volatility rpv
    LEFT JOIN
        region_price_change_frequency rpcf ON rpv.region = rpcf.region
)
SELECT
    region,
    coefficient_of_variation,
    normalized_range,
    avg_percent_change,
    avg_hours_between_changes,
    changes_per_instance,
    volatility_score,
    -- Classify regions into volatility categories
    CASE 
        WHEN volatility_score >= 0.7 THEN 'high'
        WHEN volatility_score >= 0.3 THEN 'medium'
        ELSE 'low'
    END AS volatility_category,
    -- Rank regions by volatility (1 = most volatile)
    rank() OVER (ORDER BY volatility_score DESC) AS volatility_rank
FROM
    combined_metrics
ORDER BY
    volatility_score DESC;

-- 4. Instance type volatility within regions
CREATE OR REPLACE VIEW region_instance_type_volatility AS
WITH instance_price_stats AS (
    SELECT 
        il.region,
        il.instance_type,
        stddev(sp.spot_price) AS price_stddev,
        avg(sp.spot_price) AS price_avg,
        count(*) AS price_count
    FROM 
        spot_prices sp
    JOIN 
        instance_locations il ON sp.id_instance = il.id
    WHERE
        sp.price_timestamp >= now() - interval '90 days'
    GROUP BY 
        il.region, il.instance_type
    HAVING 
        count(*) > 30  -- Ensure enough data points
)
SELECT 
    region,
    instance_type,
    price_stddev,
    price_avg,
    price_stddev / NULLIF(price_avg, 0) AS coefficient_of_variation,
    price_count,
    -- Rank instance types within each region by volatility
    rank() OVER (PARTITION BY region ORDER BY price_stddev / NULLIF(price_avg, 0) DESC) AS volatility_rank_in_region
FROM 
    instance_price_stats
ORDER BY 
    region, coefficient_of_variation DESC;

-- 5. Time-based volatility patterns by region
CREATE OR REPLACE VIEW region_time_volatility AS
WITH hourly_stats AS (
    SELECT 
        il.region,
        date_trunc('hour', sp.price_timestamp) AS hour_bucket,
        avg(sp.spot_price) AS avg_price,
        stddev(sp.spot_price) AS stddev_price
    FROM 
        spot_prices sp
    JOIN 
        instance_locations il ON sp.id_instance = il.id
    WHERE
        sp.price_timestamp >= now() - interval '30 days'
    GROUP BY 
        il.region, date_trunc('hour', sp.price_timestamp)
)
SELECT 
    region,
    -- Time series volatility (stddev of hourly average prices)
    stddev(avg_price) AS time_series_volatility,
    -- Average hourly internal volatility
    avg(stddev_price) AS avg_hourly_volatility,
    -- Count of hours with data
    count(*) AS hour_count
FROM 
    hourly_stats
GROUP BY 
    region
ORDER BY 
    time_series_volatility DESC;


-- region_price_volatility:
--     price_stddev: Standard deviation of spot prices. Look for: Higher values indicate greater price variability.
--     price_avg: Average spot price. Look for: Baseline price level in the region.
--     price_min: Minimum spot price. Look for: Lowest price point.
--     price_max: Maximum spot price. Look for: Highest price point.
--     price_range: Difference between max and min prices. Look for: Overall price spread.
--     coefficient_of_variation: Standard deviation divided by the average price. Look for: Standardized measure of volatility, useful for comparing regions with different average prices. Higher values mean more volatility relative to the average price.
--     normalized_range: Price range divided by the average price. Look for: Another standardized measure of price spread relative to the average price.
--     price_count: Number of price data points. Look for: Data density; low counts might indicate unreliable metrics.

-- region_price_change_frequency:
--     avg_hours_between_changes: Average time (in hours) between price changes. Look for: Lower values indicate more frequent price changes.
--     avg_percent_change: Average percentage change in price. Look for: Magnitude of typical price adjustments. Higher values mean larger price swings.
--     total_changes: Total number of price changes. Look for: Overall activity level.
--     significant_changes: Number of price changes exceeding 5%. Look for: Frequency of large price shocks.
--     num_instance_types: Number of unique instance types in the region. Look for: Diversity of instance offerings.
--     changes_per_instance: Average number of price changes per instance type. Look for: Normalized measure of price change velocity regardless of region size.

-- region_volatility_classification:
--     coefficient_of_variation: (From region_price_volatility). Look for: Higher values indicate more volatility relative to the average price.
--     normalized_range: (From region_price_volatility). Look for: Another standardized measure of price spread relative to the average price.
--     avg_percent_change: (From region_price_change_frequency). Look for: Magnitude of typical price adjustments. Higher values mean larger price swings.
--     avg_hours_between_changes: (From region_price_change_frequency). Look for: Lower values indicate more frequent price changes.
--     changes_per_instance: (From region_price_change_frequency). Look for: Normalized measure of price change velocity regardless of region size.
--     volatility_score: Combined volatility score. Look for: Overall volatility level, used for classification.
--     volatility_category: 'high', 'medium', or 'low'. Look for: Categorization of regions based on volatility.
--     volatility_rank: Rank of the region by volatility. Look for: Relative volatility compared to other regions.

-- region_instance_type_volatility:
--     price_stddev: Standard deviation of spot prices for a specific instance type. Look for: Higher values indicate greater price variability for that instance type.
--     price_avg: Average spot price for a specific instance type. Look for: Baseline price level for that instance type.
--     coefficient_of_variation: Standard deviation divided by the average price for a specific instance type. Look for: Standardized measure of volatility for that instance type.
--     price_count: Number of price data points for a specific instance type. Look for: Data density; low counts might indicate unreliable metrics.
--     volatility_rank_in_region: Rank of the instance type by volatility within its region. Look for: Relative volatility of instance types within a region.

-- region_time_volatility:
--     time_series_volatility: Standard deviation of hourly average prices. Look for: Volatility of the average price over time.
--     avg_hourly_volatility: Average of the hourly standard deviations. Look for: Typical price variation within an hour.
--     hour_count: Number of hours with data. Look for: Data coverage over time.