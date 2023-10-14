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
- region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
- av_zone (str): The availability zone where the spot price was observed. (e.g. a)
- instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
- product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
- spot_price (float): The spot price observed. (e.g. 0.012345)
- price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
- retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)*/

-- TODO: si start es igual que end, los selecciona?
SELECT region, av_zone, instance_type, product_description, retrieval_timestamp
FROM spot_prices
WHERE 
    region = %(region)s
    AND retrieval_timestamp >= %(start_time)s
    AND retrieval_timestamp < %(end_time)s
GROUP BY region, av_zone, instance_type, product_description;