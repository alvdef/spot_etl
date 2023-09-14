import os
import re
import csv
from datetime import datetime
import pandas as pd

from .storage import Storage
from ..empty_logger import empty_logger
from .utils import cast_spot_tuple_format, regex_filename, create_log_message, stats_to_tuple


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
    
    
    def get_prices(self, region: str = None, av_zone: str = None, instance_type: str = None, product_description: str = None, 
                    spot_price: float = None, price_timestamp: 'tuple[datetime, datetime]' = (None, None), 
                    retrieval_timestamp: 'tuple[datetime, datetime]' = (None, None)) -> 'list[tuple]':
        try:
            # create a regex pattern to match the file names
            patterns = regex_filename(region, retrieval_timestamp)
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
        
        
        self.logger.info(create_log_message(tuples, region, av_zone, instance_type, product_description, spot_price, price_timestamp, retrieval_timestamp))        
            
        return tuples
    
    
    def insert_price_array(self, region: str, spot_array: list) -> int:
        spot_array = [cast_spot_tuple_format(spot_tuple) for spot_tuple in spot_array]
        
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
        
        
    def insert_price_stats(self, stats: 'list[dict]') -> int:
        try:
            file_name = f"spot_stats.csv"
            file_path = os.path.join(self.location, file_name)

            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'instance_type', 'prod_desc', 'num_prices', 'on-demand-spot', 'min', 'max', 'mean', 'median',
                                     'q1', 'q3', 'd1', 'd2', 'd3', 'd4', 'd5', 'd6', 'd7', 'd8', 'd9', 'd10', 'start_time', 'end_time'])
                writer.writerows(stats)

            length = len(stats)
            self.logger.info(f"Inserted {length} stats tuples into file {file_name}")
            return length
        
        except Exception as e:
            self.logger.error(f"Error writing spot prices to file: {e}", exc_info=True)
            return None
    
    
    def insert_retrieval_log(self, log: dict) -> None:
        try:
            file_name = f"retrieval_logs.csv"
            file_path = os.path.join(self.location, file_name)
            
            with open(file_path, 'a', newline='') as f:
                writer = csv.writer(f)

                # Add column names if file is empty
                if os.path.getsize(file_path) == 0:
                    writer.writerow(['region', 'num_insertions', 'num_new_prices', 'num_az', 'num_instance_types', 'start_time', 'end_time'])

                writer.writerow([log['region'], log['num_insertions'], log['num_new_prices'], log['num_az'], log['num_instance_types'], log['start_time'], log['end_time']])
            
        except Exception as e:
            self.logger.error(f"Error writing retrieval log: {e}", exc_info=True)
