import concurrent.futures
import argparse
from dotenv import load_dotenv
import os

import data_collection as dc
import data_storage as ds


def insert_spot_prices(database: ds.DBClient, region: str, hours=1):
    print(f"Inserting spot prices for {region}...")
    ec2_reg = dc.EC2RegionClient(region)
    spot_prices = ec2_reg.spot_prices(hours)
    
    return database.insert_spot_array(spot_prices)
    
    

def last_hour():
    print('last hour')
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = [executor.submit(insert_spot_prices, database, region) for region in regions]
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"An error occurred: {e}")


def last_days(days: int):
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = []        
        for hour in range(1, days*24+1):
            futures += [executor.submit(insert_spot_prices, database, region, hour) for region in regions]
        
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"An error occurred: {e}")



if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--days", type=int, nargs='?', help="number of days to retrieve spot prices for")
    args = parser.parse_args()
    print(args)
    
    load_dotenv() # load environment variables from .env file
    db_host = os.getenv("DB_HOST")
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_name = os.getenv("DB_NAME")
    
    print(f"Connecting to database at {db_host}...")
    database = ds.DBClient(str(db_host), str(db_name), str(db_user), str(db_password))
    print("Connected to database")
    
    regions = ['eu-west-1']
    # regions = dc.get_regions()
    print(f"Regions: {regions}")
    
    if args.days is not None:
        if isinstance(args.days, int):
            last_days(args.days)
        else:
            raise ValueError("Invalid number of days")
    else:
        last_hour()
