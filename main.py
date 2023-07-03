import concurrent.futures
from dotenv import load_dotenv
import os

import data_collection as dc
import data_storage as ds


def print_spot_prices(region):
    ec2_reg = dc.EC2RegionClient(region)
    spot_prices = ec2_reg.spot_prices()
    



def main():
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT")
    db_name = os.getenv("DB_NAME")
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    
    ds.RDSRegionClient(str(db_host), str(db_port), str(db_name), str(db_user), str(db_password))
    
    # regions = dc.get_regions()
    regions = ['us-west-2']
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = [executor.submit(print_spot_prices, region) for region in regions]
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"An error occurred: {e}")


if __name__ == "__main__":
    main()
