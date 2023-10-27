"""
This module contains classes and functions for collecting data from AWS EC2 instances.
"""

import multiprocessing
import os
import subprocess
import tempfile
import boto3
import botocore.exceptions
import concurrent.futures
from datetime import datetime, timedelta
import wget
import pandas as pd

from ..empty_logger import empty_logger

NUM_PROCESSES = os.cpu_count()-1

def get_regions() -> list:
    '''
    Returns a list of all available regions for the EC2 service.

    Returns:
    - A list of strings representing the names of all available regions for the EC2 service.
    '''
    return [region['RegionName'] for region in boto3.client('ec2').describe_regions()['Regions']]


def format_tuple(price: dict) -> tuple:
    """
    Formats the response from describe_spot_price_history into a tuple.

    Parameters:
    - price (dict): A dictionary containing the spot price information.
    - region (str): A string representing the region name.
    - start_time (datetime): A datetime object representing the start time of the spot price history.

    Returns:
    - A tuple containing the formatted spot instance information.
    """
    return (
        price['AvailabilityZone'][:-1],
        price['AvailabilityZone'][-1],
        price['InstanceType'],
        price['ProductDescription'],
        float(price['SpotPrice']),
        price['Timestamp'].strftime('%Y-%m-%d %H:%M:%S')
    )

class AWSRegionClient:
    """
    A class representing an EC2 region client.

    Attributes:
    - ec2: A boto3 EC2 client object.
    - region: A string representing the region name.
    - availability_zones: A list of strings representing the availability zones in the region.
    - inst_ty_filter: A list of filters to apply when describing instance types.
    - product_description: A list of strings representing the product descriptions (operating systems) to use when describing spot prices.
    """
    
    FI = [
        {'Name': 'supported-usage-class',   'Values': ['spot']},
        # {'Name': 'instance-type',           'Values': ['m5.2xlarge']}
    ]

    PD = [
        "Linux/UNIX",   # "Linux/UNIX (Amazon VPC)",
        "Windows",      # "Windows (Amazon VPC)"
    ]

    def __init__(self, reg: str, logger = empty_logger.EmptyLogger(), 
                 inst_ty_filter: 'list[dict]'=FI, product_description:'list[str]'=PD):
        """
        Initializes a new instance of the AWSRegionClient class.

        Parameters:
        - logger: A logger object for logging messages.
        - reg: A string representing the region name.
        - inst_ty_filter: A list of filters to apply when describing instance types.
        """
        try:
            self.log = logger
            self.ec2 = boto3.client('ec2', region_name=reg)
            self.region = reg
            self.product_description = product_description
            self.__inst_ty_filter = inst_ty_filter
            self.__availability_zones = []
            self.__instance_types = []
            
        except botocore.exceptions.NoRegionError as e:
            self.log.error(f"Region '{reg}' is not available. Please choose a different region.", exc_info=True)
            raise e
            
    @property
    def availability_zones(self) -> list:
        '''
        Returns a list of all availability zones for the instance's region
        '''
        if not self.__availability_zones:
            self.__availability_zones = list()
            describe_args = {}
            try:
                while True:
                    response = self.ec2.describe_availability_zones(**describe_args)
                    for zone in response['AvailabilityZones']:
                        self.__availability_zones.append(zone['ZoneName'])
                    
                    if 'NextToken' not in response or response['NextToken'] == "":
                        break
                    describe_args['NextToken'] = response['NextToken']
            except botocore.exceptions.ClientError as e:
                self.log.error(f"An error occurred while getting availability zones for region '{self.region}': {e.response['Error']['Message']}", exc_info=True)
                return []

        return self.__availability_zones


    @property
    def instance_types(self) -> list:
        '''
        Returns a list of all spot prices for the specified instance type and operating system in the specified availability zone.
        '''
        if not self.__instance_types:
            self.__instance_types = list()
            describe_args = {} if not self.__inst_ty_filter else {'Filters': self.__inst_ty_filter}
            try:
                while True:
                    response = self.ec2.describe_instance_types(**describe_args)
                    for instance_type in response['InstanceTypes']:
                        self.__instance_types.append(instance_type['InstanceType'])
                    
                    if 'NextToken' not in response or response['NextToken'] == "":
                        break
                    describe_args['NextToken'] = response['NextToken']
            except botocore.exceptions.ClientError as e:
                self.log.error(f"An error occurred while getting instance types for region '{self.region}': {e.response['Error']['Message']}", exc_info=True)
                return []

        return self.__instance_types

    
    def spot_prices_hour(self, start_time: datetime) -> 'list[tuple]':
        '''
        Returns a list of the new spot prices for the last hour [start_time, start_time + 1 hour]

        Parameters:
        - start_time (datetime): The start time to collect data from.

        Returns:
        - List of tuples containing the spot prices for the specified region.
        '''
        end_time = start_time + timedelta(hours=1)
        self.log.info(f"Getting prices for {self.region} from {start_time} to {end_time}")

        try:
            spot_prices = self.__request_spot_info(self.ec2, self.instance_types, self.product_description, start_time, end_time)
        except botocore.exceptions.ClientError as e:
            self.log.error(f"An error occurred while getting spot prices for region '{self.region}': {e.response['Error']['Message']}", exc_info=True)
            return [], 0

        return spot_prices
    
    
    def get_missing_spot_prices_hour(self, records: 'list[tuple]') -> 'list[tuple]':
        """
        Retrieves missing spot prices for a given list of records.

        Parameters:
        - records: A list of tuples containing information about the spot prices to retrieve.

        Returns:
        - A list of tuples containing the retrieved spot prices and their retrieval timestamps.
        """
        def add_retrieval_timestamp(record: tuple, timestamp: datetime) -> tuple:
            record = list(record)
            return tuple(record.append(timestamp))
        
        try:
            prices = []
            with concurrent.futures.ThreadPoolExecutor as executor:
                # reg, av_zone, instance_type, product_description, retrerival_timestamp
                futures = []
                for record in records:
                    ec2_client = boto3.client('ec2', region_name=self.region)
                    futures += [executor.submit(self.__request_spot_info, ec2_client, record[2], record[3], record[4], record[4]+timedelta(hours=1), record[1])]

            for future in concurrent.futures.as_completed(futures):
                prices.append(add_retrieval_timestamp(future.result()))

            return prices
        
        except Exception as e:
            self.log.error(f"An error occurred while getting missing spot prices for region '{self.region}': {e}", exc_info=True)
            return []


    @staticmethod
    def __request_spot_info(ec2_client: boto3.client, instance_types: 'list[str]', prod_desc: 'list[str]', start_time: datetime, end_time: datetime, av_zone: str = None) -> 'list[tuple]':
        '''
        Returns a list of the new spot prices for the last hour [start_time, start_time + 1 hour]
        
        Parameters:
        - ec2_client: A boto3 EC2 client object.
        - start_time (datetime): The start time to collect data from.
        - end_time (datetime): The end time to collect data from.
        
        Returns:
        - List of tuples containing the new spot prices for the specified region.
        '''
        si_price = []
        describe_args = {
            'EndTime': end_time,
            'StartTime': start_time,
            'InstanceTypes': instance_types,
            'ProductDescriptions': prod_desc
        }
        if av_zone:
            describe_args['AvailabilityZone'] = av_zone
        
        def date_ok(start_time: datetime, end_time: datetime, timestamp: datetime) -> bool:
            return start_time <= timestamp < end_time

    
        while True:
            response = ec2_client.describe_spot_price_history(**describe_args)
            for price_info in response['SpotPriceHistory']:
                if date_ok(start_time, end_time, price_info['Timestamp']):
                    si_price.append(format_tuple(price_info))
            
            if 'NextToken' not in response or response['NextToken'] == "" \
                or si_price[-1][5] < end_time.strftime('%Y-%m-%d %H:%M:%S'):
                break
            describe_args['NextToken'] = response['NextToken']

        if (len(si_price) >= 2):
            return si_price[:-1]
        else:
            return []
        

def on_demand_prices(regions, logger) -> list:
    # file_names = [
    #     'tmpfiles/ap-northeast-1.csv', 'tmpfiles/ap-northeast-3.csv', 'tmpfiles/ap-southeast-2.csv',
    #     'tmpfiles/ap-south-1.csv', 'tmpfiles/eu-west-1.csv', 'tmpfiles/ap-southeast-1.csv',
    #     'tmpfiles/ca-central-1.csv', 'tmpfiles/eu-central-1.csv', 'tmpfiles/eu-north-1.csv',
    #     'tmpfiles/eu-west-3.csv', 'tmpfiles/us-east-2.csv', 'tmpfiles/eu-west-2.csv',
    #     'tmpfiles/us-west-2.csv', 'tmpfiles/us-east-1.csv', 'tmpfiles/us-west-1.csv',
    #     'tmpfiles/sa-east-1.csv', 'tmpfiles/ap-northeast-2.csv'
    # ]
    file_names, _ = __get_on_demand_files(regions, logger)
    # file_names = ['/tmp/tmpt7z4yijd/ap-northeast-3.csv', '/tmp/tmpt7z4yijd/ap-southeast-2.csv']
    logger.info(f"Files: {file_names}")
    combined_df = pd.concat([pd.read_csv(file, low_memory=False) for file in file_names], ignore_index=True)

    # wanted_columns = ['TermType', 'Product Family', 'Instance Type', 'Operating System', 'PricePerUnit', 'Region Code']
    
    # combined_df = combined_df[wanted_columns]
    
    linux_variants = ["Linux", "Red Hat Enterprise Linux with HA", "RHEL", "SUSE", "Ubuntu Pro"]
    combined_df['Operating System'] = combined_df['Operating System'].replace(linux_variants, 'Linux/UNIX')
    
    # Filter the DataFrame for the required conditions
    combined_df = combined_df[
        (combined_df['TermType'] == 'OnDemand') &
        (combined_df['Product Family'] == 'Compute Instance') &
        (combined_df['Operating System'] != 'NA') &
        (combined_df['PricePerUnit'] > 0)
    ]
    
    # Find the row with the lowest price for each combination of Region, Instance Type, and Operating System
    lowest_price_rows = combined_df.groupby(['Region Code', 'Instance Type', 'Operating System'])['PricePerUnit'].idxmin()
    
    # Select the rows based on the indices
    result_df = combined_df.loc[lowest_price_rows, ['Region Code', 'Instance Type', 'Operating System', 'PricePerUnit']]
    
    return list(result_df.to_records(index=False))
   
    
def __get_on_demand_files(regions, logger):

    client = boto3.client('pricing', region_name='us-east-1')
    paginator = client.get_paginator('list_price_lists')
    
    response_iterator = paginator.paginate(
        ServiceCode='AmazonEC2',
        EffectiveDate=datetime.now(),
        CurrencyCode='USD'
    )

    price_lists_data = []  # Create a list to store the data
    regions_that_appear = []
    
    if not regions:
        regions = get_regions()
        
    for page in response_iterator:
        for price_list in page['PriceLists']:
            if price_list['RegionCode'] in regions:
                regions_that_appear.append(price_list['RegionCode'])
                
            price_lists_data.append(price_list)

    missing_regions = [region for region in regions if region not in regions_that_appear]
    logger.info(f"Missing regions: {missing_regions}")
    urls = []
    for price_list in price_lists_data:
        response = client.get_price_list_file_url(
            PriceListArn=price_list['PriceListArn'],
            FileFormat='CSV'
        )
        url = response['Url']
        region = url.split('/')[-2]
        if region in regions:
            urls.append(response['Url'])
            
    logger.info(urls)
    
    with multiprocessing.Pool(NUM_PROCESSES) as pool:
        temp_dir = tempfile.mkdtemp()
        logger.info(f"Downloading {len(urls)} files to {temp_dir}")
        file_paths = pool.starmap(download_file, [(url, temp_dir) for url in urls])

    logger.info("finished downloading")
    return file_paths, missing_regions

def download_file(url, temp_dir):
    path = wget.download(url, out=os.path.join(temp_dir, f"{url.split('/')[-2]}.csv"))
    subprocess.run(f"sed -i '1,5d' {path}", shell=True)
    return path