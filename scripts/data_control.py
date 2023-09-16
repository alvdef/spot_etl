"""
This module collects spot price data from AWS and ensures that there is a spot price for each instance type in each availability zone 
for every hour in the specified time range. If any spot price is missing, it is recorded in a CSV file for further analysis.

The module uses the `aws_data` package to collect the spot price data from AWS. It then uses the `local` and `postgres` packages to 
store the data locally or in a PostgreSQL database, respectively.

The `check_integrity` function is the main function that checks the integrity of the spot price data. It takes a storage object, a 
region, a start time, and an end time as input. It uses the `aws_data` package to get the availability zones, instance types, and 
product descriptions for the specified region. It then uses the `storage` object to get the spot price data for each availability zone 
and hour in the specified time range. Finally, it checks if there is a spot price for each instance type in each availability zone for 
every hour in the specified time range. If any spot price is missing, it is recorded in a set.

The `get_missing_spot_prices` function is a helper function that takes a list of futures, an instance type, and a product description 
as input. It uses the futures to get the spot price data for each availability zone and hour in the specified time range. It then checks 
if there is a spot price for the specified instance type and product description in each availability zone for every hour in the specified 
time range. If any spot price is missing, it is recorded in a set.

The `print_result` function takes a set of missing tuples and a region as input and prints the missing spot prices for that region.

The `main` function is the entry point of the module. It takes a storage object, a start time, and an end time as input. It uses the 
`aws_data` package to get the regions for which to check the integrity of the spot price data. It then uses the `concurrent.futures` 
module to run the `check_integrity` function for each region in parallel. Finally, it prints the missing spot prices for each region.

The module can be run from the command line using the `start` and `end` arguments to specify the time range and the `local` argument to 
use local storage instead of a PostgreSQL database.
"""

import argparse
from datetime import datetime, timedelta
import logging
import os
from dotenv import load_dotenv
import concurrent.futures
from pandas import date_range

from packages.data_collection import aws_data
from packages.data_storage import local, postgres

logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            logging.StreamHandler()
        ]
    )
logger = logging.getLogger()

REPORTS_DIR = './logs/missing_data' # un fichero por region


def get_missing_spot_prices(records: 'list[tuple]', instance_types: 'list[str]', product_descriptions: 'list[str]') -> 'set[tuple]':
    """
    Given a list of saved records, a list of instance types, and a list of product descriptions, return a set of missing tuples.

    Args:
        - records (list[tuple]): A list of saved records.
        - instance_types (list[str]): A list of instance types.
        - product_descriptions (list[str]): A list of product descriptions.
        
    Returns:
        - set[tuple]: A set of missing tuples.
    """
    if not records:
        return set()
    
    retreival_timestamp = records[0][4]
    region = records[0][0]
    az = records[0][1]
    
    existing_tuples = {(region, az, record[2], record[3], retreival_timestamp) for record in records}
    all_tuples = {(region, az, instance_type, prod_desc, retreival_timestamp) for instance_type in instance_types for prod_desc in product_descriptions}
    missing_tuples = all_tuples - existing_tuples
    
    return missing_tuples



def check_integrity(storage, region: str, start_time: datetime, end_time: datetime) -> tuple:
    """
    Check the integrity of the data in the given storage and region between the given start and end times.

    Args:
        storage (str): The storage to check. Either "database" or "local".
        region (str): The AWS region to check.
        start_time (datetime): The start time to check from.
        end_time (datetime): The end time to check until.

    Returns:
        Tuple containing a list of missing tuples and the region checked.
    """
    try:
        aws_client = aws_data.AWSRegionClient(region, logger)
        
        futures = []
        with concurrent.futures.ThreadPoolExecutor() as executor:
            # utiliza pandas para generar las horas entre start y end. son formato timestamp
            # sumamos 1 al pasarlo a storage para comprobar que existe un precio por cada hora para cada instancia, os...
            for start in date_range(start=start_time, end=end_time, freq='H'):
                end = start + timedelta(hours=1)
                futures += [executor.submit(storage.get_instance_os, region, start, end)]

            missing_tuples = set()
            for future in concurrent.futures.as_completed(futures):
                missing_tuples.update(get_missing_spot_prices(future.result(), aws_client.instance_types, aws_client.product_description))
                            
        return missing_tuples, region
                
    except Exception as e:
        logger.error(f"An error occurred: {e}", exc_info=True)
        return False


import os

def write_missing_tuples_to_file(missing_tuples, region: str):
    """
    Write the missing tuples to a file for the given region.

    Args:
        missing_tuples (list): A list of missing tuples.
        region (str): The region checked.
    """
    if missing_tuples:
        filename = f"{REPORTS_DIR}/{region}.txt"
        logger.warning(f"{len(missing_tuples)} entries missing in {region}. Writing to {filename}...")
        
        os.makedirs(os.path.dirname(filename), exist_ok=True) # create the directory if it doesn't exist
        with open(filename, 'w') as f:
            f.write(f"{'Region':<20} {'Availability Zone':<20} {'Instance Type':<20} {'Product Description':<30} {'Timestamp':<30}\n")
            for missing_tuple in missing_tuples:
                f.write(f"{missing_tuple[0]:<20} {missing_tuple[1]:<20} {missing_tuple[2]:<20} {missing_tuple[3]:<30} {missing_tuple[4]:<30}\n")
    else:
        logger.info(f"All data present in {region}")
    

def main(storage, start_time: datetime, end_time: datetime) -> bool:
    """
    Check the integrity of the data in the given storage between the given start and end times.

    Args:
        storage (str): The storage to check. Either "database" or "local".
        start_time (datetime): The start time to check from.
        end_time (datetime): The end time to check until.

    Returns:
        True if the check completed successfully.
    """
    regions = aws_data.get_regions()
    # regions = ['ap-south-1']
    
    with concurrent.futures.ThreadPoolExecutor() as executor:
        # comprobamos la integridad de los datos por regiones, lanzamos un thread para cada una
        futures = [executor.submit(check_integrity, storage, region, start_time, end_time) for region in regions]
        
        for future in concurrent.futures.as_completed(futures):
            try:
                # obtenemos los datos que faltan y la region que se ha comprobado imprime el resultado
                missing_tuples, region = future.result()
                write_missing_tuples_to_file(missing_tuples, region)

            except Exception as e:
                logger.error(f"An error occurred: {e}", exc_info=True)
                return False
    return True


if __name__ == "__main__":
    """
    Entry point for the script. Parses command line arguments and starts the integrity check.
    """
    logger.info(f"Starting execution at {datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-s", "--start", type=str, help="start time in format YYYY-MM-DD-HH")
    parser.add_argument("-e", "--end", type=str, help="end time in format YYYY-MM-DD-HH")
    parser.add_argument("-l", "--local", action="store_true", help="check local storage instead of database")
    args = parser.parse_args()

    storage = None
    if not args.local:
        logger.info("Using database storage...")
        load_dotenv()
        host = str(os.getenv('host'))
        user_name = str(os.getenv('USER_NAME'))
        password = str(os.getenv('PASSWORD'))
        db_name = str(os.getenv('DB_NAME'))
        storage = postgres.PostgresClient(host, user_name, password, db_name, logger)
    else:
        logger.info("Using local storage...")
        storage = local.LocalStorage("/home/alvarodefrancisco/beca/spot_data_test", logger)
        
    start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
    end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")
    
    if main(storage, start_time, end_time):
        exit(0)
    else:
        exit(1)