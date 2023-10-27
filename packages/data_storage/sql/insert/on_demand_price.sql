INSERT INTO on_demand_prices (region, instance_type, product_description, on_demand_price)
VALUES 
    (%s, %s, %s, %s)
ON CONFLICT (region, instance_type, product_description) DO UPDATE
SET 
    on_demand_price = EXCLUDED.on_demand_price;
    