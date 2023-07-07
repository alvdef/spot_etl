'''
Para ejecutar recomendado dejar en segundo plano: 
- nohup /bin/python3 main.py &
- programar crontab (crontab -e): 0 * * * * /bin/python3 /ruta/al/archivo/main.py

main.py -d x -> inserta datos de los ultimos x dias para todas las horas
main.py -> inserta datos de la ultima hora para todas las regiones
'''

import concurrent.futures
import argparse
from dotenv import load_dotenv
import os

import data_collection as dc
import data_storage as ds


def insert_spot_prices(database: ds.DBClient, region: str, hours=1) -> int:
    """
    Inserts spot prices into the database for a given region and time period.

    Args:
        database (ds.DBClient): The database client object.
        region (str): The AWS region to retrieve spot prices for.
        hours (int, optional): The number of hours to retrieve spot prices for. Defaults to 1.

    Returns:
        int: The number of spot prices inserted into the database.
    """
    ec2_reg = dc.EC2RegionClient(region)
    spot_prices = ec2_reg.spot_prices(hours)
    
    return database.insert_spot_array(spot_prices)
    
    

def last_hour():
    """
    Retrieves and inserts the latest spot prices into the database.
    """
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = [executor.submit(insert_spot_prices, database, region) for region in regions]
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"An error occurred: {e}")
                exit(1)


def last_days(days: int):
    """
    Retrieves and inserts spot prices for the last n days into the database.

    Args:
        days (int): The number of days to retrieve spot prices for.
    """
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures = []        
        for hour in range(1, days*24+1):
            futures += [executor.submit(insert_spot_prices, database, region, hour) for region in regions]
        
        for future in concurrent.futures.as_completed(futures):
            try:
                future.result()
            except Exception as e:
                print(f"An error occurred: {e}")
                exit(1)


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
    
    database = ds.DBClient(str(db_host), str(db_name), str(db_user), str(db_password))
    
    # TODO: descomentar linea de abajo y comentar la siguiente para obtener todas las regiones
    regions = ['eu-west-1']
    # regions = dc.get_regions()
    
    if args.days is not None:
        if isinstance(args.days, int):
            last_days(args.days)
        else:
            raise ValueError("Invalid number of days")
    else:
        last_hour()

    exit(0)