"""
This module contains classes and functions for collecting data from AWS EC2 instances.
"""

import boto3
import botocore.exceptions
import concurrent.futures
from pandas import date_range
from datetime import datetime, timedelta
import json

from ..empty_logger import empty_logger


def get_regions() -> list:
    '''
    Returns a list of all available regions for the EC2 service.

    Returns:
    - A list of strings representing the names of all available regions for the EC2 service.
    '''
    return [region['RegionName'] for region in boto3.client('ec2').describe_regions()['Regions']]


def format_tuple(price: dict, start_time: datetime) -> tuple:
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
        price['Timestamp'].strftime('%Y-%m-%d %H:%M:%S'),
        start_time.strftime('%Y-%m-%d %H:%M:%S')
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
    
    
    def on_demand_price(self, region: str, instance_type: str, product_description: str) -> float:
        """ Get the on-demand price for a given instance type and product description.

        Args:
            region (str): The region to get the price for.
            instance_type (str): The instance type to get the price for.
            product_description (str): The product description to get the price for. (Windows, Linux, RHEL, SUSE)

        Returns:
            float: The on-demand price for the given instance type and product description.
        """
        return 0.0
        try:
            pricing_client = boto3.client('pricing', region_name=region)
            product = self.__request_on_demand_price(pricing_client, region, instance_type, product_description)

            for on_demand in product['terms']['OnDemand'].values():
                for price_dimensions in on_demand['priceDimensions'].values():
                    return float(price_dimensions['pricePerUnit']['USD'])
        
            return 0.0
        
        except botocore.exceptions.ClientError as e:
            self.log.error(f"Error requesting on-demand price ({self.region}): {e.response['Error']['Message']}", exc_info=True)
            return 0.0
        except Exception as e:
            self.log.error(f"Error parsing on-demand price ({self.region}): {e}", exc_info=True)
            return 0.0
    

    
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
            spot_prices = self.__request_spot_info(self.ec2, self.product_description, self.instance_types, start_time, end_time)
        except botocore.exceptions.ClientError as e:
            self.log.error(f"An error occurred while getting spot prices for region '{self.region}': {e.response['Error']['Message']}", exc_info=True)
            return [], 0

        return spot_prices
    
    
    @staticmethod
    def __request_on_demand_price(pricing_client: boto3.client, region: str, instance_type: str=None, product_description: str=None) -> float:
        """Get the on-demand price for a given instance type and product description.

        Args:
            region (str): The region to get the on-demand price for. Defaults to None.
            instance_type (str): The instance type to get the on-demand price for. Defaults to None.
            product_description (str): The product description to get the on-demand price for. Defaults to None.

        Returns:
        """
        filters = [
            {'Type': 'TERM_MATCH', 'Field': 'termType', 'Value': 'OnDemand'},
            {'Type': 'TERM_MATCH', 'Field': 'regionCode', 'Value': region},
            {'Type': 'TERM_MATCH', 'Field': 'instanceType', 'Value': instance_type},
            {'Type': 'TERM_MATCH', 'Field': 'operatingSystem', 'Value': product_description}
        ]
        describe_args = {
            'ServiceCode': 'AmazonEC2', 
            'Filters': filters
        }
        response = pricing_client.get_products(**describe_args)

        return json.loads(response['PriceList'][0])


    @staticmethod
    def __request_spot_info(ec2_client: boto3.client, prod_desc: 'list[str]', instance_types: 'list[str]', start_time: datetime, end_time: datetime) -> 'list[tuple]':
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
        
        def date_ok(start, end, date):
            return start.replace(tzinfo=None) <= date.replace(tzinfo=None) < end.replace(tzinfo=None)
        
        while True:
            response = ec2_client.describe_spot_price_history(**describe_args)
            for price_info in response['SpotPriceHistory']:
                if date_ok(start_time, end_time, price_info['Timestamp']):
                    si_price.append(format_tuple(price_info, start_time))
            
            if 'NextToken' not in response or response['NextToken'] == "" \
                or si_price[-1][5] < end_time.strftime('%Y-%m-%d %H:%M:%S'):
                break
            describe_args['NextToken'] = response['NextToken']

        if (len(si_price) >= 2):
            return si_price[:-1]
        else:
            return []