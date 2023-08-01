"""_summary_
- comprueba que hay un precio por instancia por hora

: mira que precio falla y a que hora -> csv
"""

import argparse
import datetime
import logging
import os
from dotenv import load_dotenv


from ..packages.data_collection import aws_data
from ..packages.data_storage import local, postgres


def check_integrity(storage, ):
    """
    """
    
    
    pass

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler("debug.log"),
            # logging.StreamHandler()
        ]
    )
    logger = logging.getLogger()
    logger.info(f"Starting execution at {datetime.datetime.now()}")
    
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--days", type=int, nargs='?', help="number of days to retrieve spot prices for")
    parser.add_argument("-l", "--local", action="store_true", help="store data locally instead of in the database")
    args = parser.parse_args()
    logger.info(args)

    if not args.local:
        logger.info("Using database storage...")
        load_dotenv()
        rds_host = str(os.getenv('RDS_HOST'))
        user_name = str(os.getenv('USER_NAME'))
        password = str(os.getenv('PASSWORD'))
        db_name = str(os.getenv('DB_NAME'))
        storage = postgres.PostgresClient(rds_host, user_name, password, db_name, logger)
    else:
        logger.info("Using local storage...")
        storage = local.LocalStorage(logger)
        
    
