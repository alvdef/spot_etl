/*
This SQL query selects the instance type and product description from the 'spot_prices' table where the region, 
availability zone, retrieval timestamp are within the specified time range. 
The query groups the results by instance type and product description. 

Input:
- region: the region to filter by
- availability_zone: the availability zone to filter by
- start_time: the start time of the time range to filter by
- end_time: the end time of the time range to filter by

Output:
- instance_type: the type of instance
- product_description: the description of the product (os)
*/
SELECT instance_type, product_description
FROM spot_prices
WHERE 
    region = %(region)s
    AND availability_zone = %(availability_zone)s
    AND retrieval_timestamp > %(start_time)s
    AND retrieval_timestamp < %(end_time)s
GROUP BY instance_type, product_description;