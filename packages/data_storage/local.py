import os
import re
import csv
from datetime import datetime
import pandas as pd

from .storage import Storage
from ..empty_logger import empty_logger


class LocalStorage(Storage):
    """
    A class that provides methods to interact with local storage for spot price data.
    """
         
    def __init__(self, location: str, logger = empty_logger) -> None:
        """
        Initializes a LocalStorage object.

        Parameters:
            - location (str): The path to the directory where the local storage is located.
            - logger: An object that provides logging functionality.
        """
        self.logger = logger
        if not os.path.exists(location):
            os.makedirs(location)
            self.logger.info(f"Directory did not exist. Created local storage directory: {location}")
        else:
            self.logger.info(f"Using local storage directory: {location}")
        
        self.location = location

    """
    def get_instance_os(self, region: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
        # al ser un set no se repiten los valores
        tuples = set()               
        try:
            date_range = pd.date_range(start=start_time, end=end_time, freq='D')
            
            for date in date_range:
                date_str = date.date().strftime('%Y-%m-%d')
                file_name = f"spot_{date_str}_{region}.csv"
                file_path = os.path.join(self.location, file_name)
                
                with open(file_path, 'r') as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) == 7:
                            timestamp = datetime.strptime(row[6], '%Y-%m-%d %H:%M:%S')
                            if row[0] == region and start_time <= timestamp < end_time:
                                # (reg, az, instance_type, product_description, ret_timestamp)
                                tuple = (row[0], row[1], row[2], row[3], row[6])
                                tuples.add(tuple)
        
        except Exception as e:
            self.logger.error(f"Error retrieving data: {e}", exc_info=True)
            return None
        
        if tuples:
            self.logger.info(f"Retrieved {len(tuples)} prices from local \t({start_time} -- {end_time}) \tregion: {region}")
        
        return list(tuples)
    """
    
    def get_instance_os(self, region: str, start_time: datetime, end_time: datetime) -> 'list[tuple]':
        tuples = set()               
        try:
            date_range = pd.date_range(start=start_time, end=end_time, freq='D')
            
            for date in date_range:
                date_str = date.date().strftime('%Y-%m-%d')
                file_name = f"spot_{date_str}_{region}.csv"
                file_path = os.path.join(self.location, file_name)
                
                df = pd.read_csv(file_path)
                df = df[(df['region'] == region) & (df['price_timestamp'] >= start_time) & (df['price_timestamp'] < end_time)]
                
                tuples |= set([tuple(x) for x in df[['region', 'av_zone', 'instance_type', 'product_description', 'retrieval_timestamp']].to_numpy()])
        
        except Exception as e:
            self.logger.error(f"Error retrieving data: {e}", exc_info=True)
            return None
        
        if tuples:
            self.logger.info(f"Retrieved {len(tuples)} prices from local \t({start_time} -- {end_time}) \tregion: {region}")
        
        return list(tuples)        
    
    
    def insert_price_array(self, region: str, spot_array: list) -> int:
        spot_array = [self.cast_spot_tuple_format(spot_tuple) for spot_tuple in spot_array]
        
        if not spot_array:
            return 0

        try:
            date_str = spot_array[0][6].date().strftime('%Y-%m-%d')
            file_name = f"spot_{date_str}_{region}.csv"
            file_path = os.path.join(self.location, file_name)

            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'av_zone', 'instance_type', 'product_description', 'spot_price', 'price_timestamp', 'retrieval_timestamp'])

                writer.writerows(spot_array)

            self.logger.info(f"Inserted {len(spot_array)} spot prices into file {file_name}")
            return len(spot_array)
        
        except Exception as e:
            self.logger.error(f"Error writing spot prices to file: {e}", exc_info=True)
            return None
        
        
    def get_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                    spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = (None, None), 
                    retrieval_timestamp: 'tuple[datetime, datetime]' = (None, None)) -> 'list[tuple]':
        try:
            # create a regex pattern to match the file names
            patterns = self.regex_filename(region, retrieval_timestamp)
            if not patterns:
                self.logger.error(f"Invalid retrieval timestamp: {retrieval_timestamp}", exc_info=True)
                return []

            # filter the file names based on the regex pattern
            file_names = (name for name in os.listdir(self.location) for pattern in patterns if re.match(pattern, name))

            tuples = []
            for file_name in file_names:
                file_path = os.path.join(self.location, file_name)
                
                with open(file_path, 'r') as f:
                    reader = csv.DictReader(f)
                    row = next(reader, None)
                    if not row:
                        continue

                    # filter the rows based on the search criteria
                    rows = filter(lambda r: (not region or r['region'] == region) and
                                            (not av_zone or r['av_zone'] == av_zone) and
                                            (not instance_type or r['instance_type'] == instance_type) and
                                            (not product_description or r['product_description'] == product_description) and
                                            (not spot_price or float(r['spot_price']) == spot_price) and
                                            (not price_timestamp or price_timestamp[0] <= datetime.strptime(r['price_timestamp'], '%Y-%m-%d %H:%M:%S') < price_timestamp[1]) and
                                            (not retrieval_timestamp or retrieval_timestamp[0] <= datetime.strptime(r['retrieval_timestamp'], '%Y-%m-%d %H:%M:%S') < retrieval_timestamp[1]), reader)

                    # create the tuples
                    tuples.extend((row['region'], row['av_zone'], row['instance_type'], row['product_description'], float(row['spot_price']), datetime.strptime(row['price_timestamp'], '%Y-%m-%d %H:%M:%S'), datetime.strptime(row['retrieval_timestamp'], '%Y-%m-%d %H:%M:%S')) for row in rows)

        except Exception as e:
            self.logger.error(f"Error retrieving data: {e}", exc_info=True)
            return None
        
        if tuples:
            log_message = f"Retrieved {len(tuples)} prices from local"
            if region:
                log_message += f"\tregion: {region}"
            if av_zone:
                log_message += f"\tav_zone: {av_zone}"
            if instance_type:
                log_message += f"\tinstance_type: {instance_type}"
            if product_description:
                log_message += f"\tproduct_description: {product_description}"
            if spot_price:
                log_message += f"\tspot_price: {spot_price}"
            if price_timestamp:
                log_message += f"\tprice_timestamp: {price_timestamp}"
            if retrieval_timestamp:
                log_message += f"\tretrieval_timestamp: {retrieval_timestamp}"
            self.logger.info(log_message)
            
        return tuples


    def cast_spot_tuple_format(self, spot_tuple: tuple) -> bool:
        """
        Casts the strings to the required type. Then checks if the given tuple follows the specified format: 
        - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
        - availability_zone (str): The availability zone where the spot price was observed. (e.g. a)
        - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
        - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
        - spot_price (float): The spot price observed. (e.g. 0.012345)
        - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
        - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)

        Parameters:
        - spot_tuple (tuple): A tuple containing the spot instance information.

        Returns:
        - bool: True if the tuple follows the specified format, False otherwise.
        """
        try:
            spot_tuple = list(spot_tuple)  # Convertir la tupla a lista
            spot_tuple[5] = datetime.strptime(spot_tuple[5], '%Y-%m-%d %H:%M:%S')
            spot_tuple[6] = datetime.strptime(spot_tuple[6], '%Y-%m-%d %H:%M:%S')

            return tuple(spot_tuple)  # Convertir la lista modificada de nuevo a tupla
        
        except Exception as e:
            self.logger.warning(f"Invalid spot tuple format for tuple {spot_tuple}: {e}", exc_info=True)
            return False



    @staticmethod
    def regex_filename(region: str, retrieval_timestamp: 'tuple[datetime, datetime]') -> 'list[str]':
        """
        Given a region and a retrieval timestamp, returns a list of regex patterns for matching filenames of local data storage files.
        
        Args:
        - region (str): The region for which to retrieve data.
        - retrieval_timestamp (tuple[datetime, datetime]): A tuple containing the start and end timestamps for data retrieval.
        
        Returns:
        - patterns (list[str]): A list of regex patterns for matching filenames of local data storage files.
        """
        start_time, end_time = retrieval_timestamp
        if not end_time or not start_time or end_time < start_time:
            return None
        
        base_pattern = r"spot_"
        if region:
            base_pattern += fr"_{region}"
        else:
            base_pattern += r"_.*"
        
        patterns = []
        # para cada dia entre start y end creamos un patron regex (cada dia es un fichero)
        for date in pd.date_range(start=start_time, end=end_time, freq='D'):
            date_str = date.date().strftime('%Y-%m-%d')
            pattern = base_pattern + fr"_{date_str}" + r"\.csv$" # spot_region_date.csv
            patterns.append(pattern)
    
        return patterns
    

    def write_retrieval_log(self, stats: dict) -> None:
        try:
            file_name = f"retrieval_logs.csv"
            file_path = os.path.join(self.location, file_name)
            
            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'num_insertions', 'num_new_prices', 'num_az', 'num_instance_types', 'start_time', 'end_time'])

                writer.writerow([stats['region'], stats['num_insertions'], stats['num_new_prices'], stats['num_az'], stats['num_instance_types'], stats['start_time'], stats['end_time']])
            
        except Exception as e:
            self.logger.error(f"Error writing retrieval log: {e}", exc_info=True)
