import argparse
from datetime import datetime, timedelta
import logging
import os
import concurrent.futures
from pandas import date_range

from packages.data_collection import aws_data
from packages.data_storage import local, postgres, storage

logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(f"./logs/{os.path.splitext(os.path.basename(__file__))[0]}.log"),
            logging.StreamHandler()
        ]
    )
logger = logging.getLogger()


def get_missing_spot_prices_hour(records: 'list[tuple]', availability_zones: 'list[str]', instance_types: 'list[str]', product_descriptions: 'list[str]') -> 'set[tuple]':
    """
    Given a list of saved records, a list of instance types, and a list of product descriptions, 
    return a set of missing tuples.

    Args:
        - records (list[tuple]): A list of saved records.
        - instance_types (list[str]): A list of instance types.
        - product_descriptions (list[str]): A list of product descriptions.
        
    Returns:
        - set[tuple]: A set of missing tuples.
    """
    if not records:
        return set(), {'region': None, 'on_storage': 0, 'num_combos': 0, 'num_missing_combos': 0, 'num_duplicates': 0}
    
    # Get the retrieval timestamp and region from the first record
    retreival_timestamp = records[0][4]
    region = records[0][0]
    
    # Create a set of existing tuples from the records
    existing_tuples = {(region, record[1], record[2], record[3], retreival_timestamp) for record in records}
    
    # Create a set of all possible tuples
    all_tuples = {(region, availability_zone[-1], instance_type, product_description, retreival_timestamp) 
                  for instance_type in instance_types 
                  for product_description in product_descriptions 
                  for availability_zone in availability_zones}
    
    # Get the set of missing tuples by subtracting the existing tuples from the set of all tuples
    missing_tuples = all_tuples - existing_tuples
    
    stats = {
        'region': region,
        'on_storage': len(records),
        'num_combos': len(all_tuples),
        'num_missing_combos': len(missing_tuples),
        'num_duplicates': len(records) - len(all_tuples.intersection(existing_tuples)),
    }
    
    return missing_tuples, stats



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

            all_missing_tuples = set()
            for future in concurrent.futures.as_completed(futures):
                missing_tuples, stats = get_missing_spot_prices_hour(future.result(), 
                    aws_client.availability_zones, aws_client.instance_types, aws_client.product_description)
                
                all_missing_tuples.update(missing_tuples)

        return all_missing_tuples, region
                
    except Exception as e:
        logger.error(f"An error occurred: {e}", exc_info=True)
        return False


def main(storage: storage.Storage, start_time: datetime, end_time: datetime) -> bool:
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
    regions = ['us-east-1']
    logger.info(f"Got the following regions: {regions}")
    
    
    with concurrent.futures.ThreadPoolExecutor() as executor:
        # comprobamos la integridad de los datos por regiones, lanzamos un thread para cada una
        futures = [executor.submit(check_integrity, storage, region, start_time, end_time) for region in regions]
        
        for future in concurrent.futures.as_completed(futures):
            try:
                # obtenemos los datos que faltan y la region que se ha comprobado imprime el resultado
                missing_tuples, region = future.result()
                storage.insert_missing_tuples(region, missing_tuples)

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
    parser.add_argument("-l", "--local", type=str, help="check local storage instead of database")
    args = parser.parse_args()

    storage = None
    if not args.local:
        from dotenv import load_dotenv
        logger.info("Using database storage...")
        load_dotenv()
        host = str(os.getenv('host'))
        user_name = str(os.getenv('USER_NAME'))
        password = str(os.getenv('PASSWORD'))
        db_name = str(os.getenv('DB_NAME'))
        storage = postgres.PostgresClient(host, user_name, password, db_name, logger)
    else:
        logger.info("Using local storage...")
        storage = local.LocalStorage(args.local, logger)
        
    start_time = datetime.strptime(args.start, "%Y-%m-%d-%H")
    end_time = datetime.strptime(args.end, "%Y-%m-%d-%H")
    
    if main(storage, start_time, end_time):
        exit(0)
    else:
        exit(1)