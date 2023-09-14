/**
 * Inserts a tuple into the 'price_stats' table to store the retrieval logs of spot prices.
 * The tuple contains the following information:
 * - region: the region where the spot price was retrieved from (e.g. us-east-1)
 * - instance_type: the type of instance for which the spot price was retrieved (e.g. m5.large)
 * - prod_desc: the product description for which the spot price was retrieved (e.g. Linux/UNIX)
 * - num_prices: the number of spot prices retrieved
 * - on_demand_spot: the ratio of on-demand price to spot price
 * - min: the minimum spot price
 * - max: the maximum spot price
 * - mean: the mean spot price
 * - median: the median spot price
 * - q1: the first quartile spot price
 * - q3: the third quartile spot price
 * - d1 to d10: the daily spot prices statistics
 * - start_time: the start time of the retrieval process
 * - end_time: the end time of the retrieval process
 *
 * The table has constraints to ensure data integrity, such as checks for valid region, instance type, and product description values, and checks for valid start and end times.
 */
-- Creates a table to store the retrieval logs of spot prices. The table has columns for region, instance type, product description, number of prices, on-demand and spot prices statistics (min, max, mean, median, and quartiles), and daily spot prices statistics (d1 to d10). The table also has columns for start and end times of the retrieval process. The table has constraints to ensure data integrity, such as checks for valid region, instance type, and product description values, and checks for valid start and end times.
INSERT INTO price_stats (
    region, instance_type, prod_desc, num_prices, on_demand_spot, min, max, mean, median, q1, q3, d1, d2, d3, d4, d5, d6, d7, d8, d9, d10, start_time, end_time
) VALUES (
    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
);
