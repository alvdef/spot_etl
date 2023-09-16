"""
This module contains classes and functions for collecting data from AWS EC2 instances.
"""

import boto3
import botocore.exceptions
import concurrent.futures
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


def format_tuple(price: dict, region: str, start_time: datetime) -> tuple:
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
        region,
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
        # {'Name': 'supported-usage-class',   'Values': ['spot']},
        # {'Name': 'instance-type',           'Values': ['g3.16xlarge']}
    ]

    PD = [
        "Linux/UNIX",   # "Linux/UNIX (Amazon VPC)",
        "Windows",      # "Windows (Amazon VPC)"
    ]


    def __init__(self, reg: str, logger = empty_logger, inst_ty_filter=FI, product_description=PD):
        """
        Initializes a new instance of the AWSRegionClient class.

        Parameters:
        - logger: A logger object for logging messages.
        - reg: A string representing the region name.
        - inst_ty_filter: A list of filters to apply when describing instance types.
        - product_description: A list of strings representing the product descriptions (operating systems) to use when describing spot prices.
        """
        try:
            self.log = logger
            self.ec2 = boto3.client('ec2', region_name=reg)
            self.region = reg
            self.inst_ty_filter = inst_ty_filter
            self.product_description = product_description
            
            # self.log.info(f"Initialized EC2 client for region '{reg}'")
            
        except botocore.exceptions.NoRegionError:
            self.log.error(f"Region '{reg}' is not available. Please choose a different region.", exc_info=True)
            exit(1)
            

    @property
    def availability_zones(self) -> list:
        '''
        Returns a list of all availability zones for the instance's region
        '''
        try:
            return [zone['ZoneName'] for zone in self.ec2.describe_availability_zones()['AvailabilityZones']]
        except botocore.exceptions.ClientError as e:
            self.log.error(f"An error occurred while getting availability zones for region '{self.region}': {e.response['Error']['Message']}", exc_info=True)
            return []


    @property
    def instance_types(self) -> list:
        '''
        Returns a list of all instance types for the instance's region
        '''
        try:
            return [instance_type['InstanceType'] for instance_type in self.ec2.describe_instance_types(Filters=self.inst_ty_filter)['InstanceTypes']]
        except botocore.exceptions.ClientError as e:
            self.log.error(f"An error occurred while getting instance types for region '{self.region}': {e.response['Error']['Message']}", exc_info=True)
            return []
    
    
    def get_on_demand_price(self, region: str=None, instance_type: str=None, product_description: str=None) -> float:
        """ Get the on-demand price for a given instance type and product description.

        Args:
            region (str): The region to get the price for.
            instance_type (str): The instance type to get the price for.
            product_description (str): The product description to get the price for. (Windows, Linux, RHEL, SUSE)

        Returns:
            float: The on-demand price for the given instance type and product description.
        """
        Filters=[]
        if (region):
            Filters.append({'Type': 'TERM_MATCH', 'Field': 'regionCode', 'Value': region})
        if (instance_type):
            Filters.append({'Type': 'TERM_MATCH', 'Field': 'instanceType', 'Value': instance_type})
        if (product_description):
            Filters.append({'Type': 'TERM_MATCH', 'Field': 'operatingSystem', 'Value': product_description})
        
        self.log.info(f"Getting on-demand price for {instance_type} in {self.region}")
        pricing_client = boto3.client('pricing', region_name=self.region)
        response = pricing_client.get_products(
            ServiceCode='AmazonEC2',
            Filters=Filters,
        )
        prices = []
        # instance_details_dict = {}
        
        for product in response['PriceList']:
            product = json.loads(product)
            instance_details = product['product']['attributes']
           
            # diferencia entre price dimension: UnusedCapacityReservation, Used, AllocatedCapacityReservation
            # TODO: voy a coger UnusedCapacityReservation, pero no se si es el correcto
            if instance_details['capacitystatus'] != 'UnusedCapacityReservation':
                continue
            
            """
            # Add instance_details to dictionary
            if instance_details['instanceType'] not in instance_details_dict:
                instance_details_dict[instance_details['instanceType']] = instance_details
            # Compare instance_details with dictionary
            else:
                for key, value in instance_details.items():
                    if value != instance_details_dict[instance_details['instanceType']][key] and key != 'instancesku':
                        self.log.info(f"Difference found in {key}: {value} != {instance_details_dict[instance_details['instanceType']][key]}")
            """
            
            # TODO: que devuelvo? el precio de la primera dimension? el de todas? 
            price_dimensions = list(product['terms']['OnDemand'].values())[0]['priceDimensions']
            for price_dimension in price_dimensions.values():
                prices.append(float(price_dimension['pricePerUnit']['USD']))
        
        if not prices:
            self.log.error(f"No prices available for {instance_type} - {product_description} in {self.region}")
            return None
            # raise ValueError(f"No prices available for {instance_type} - {product_description} in {self.region}")
        return min(prices)
    
    def spot_prices(self, start_time: datetime) -> 'tuple[list, int]':
        '''
        Returns a list with every spot price for the region.
        
        Parameters:
        - start_time (datetime): The start time to collect data from.
        
        Returns:
        - List of tuples containing the spot prices for the specified region.
        '''
        self.new_prices = 0
        self.start_time = start_time.replace(minute=0, second=0, microsecond=0)
        self.end_time = self.start_time + timedelta(hours=1)
        self.log.info(f"Getting prices for {self.region} from {self.start_time} to {self.end_time}")

        spot_prices = []
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = []
            for it in self.instance_types:
                for az in self.availability_zones:
                    ec2_client = boto3.client('ec2', region_name=self.region)
                    future = executor.submit(self.__spot_prices_it, ec2_client, az, it)
                    futures.append(future)
                        
            for future in concurrent.futures.as_completed(futures):
                spot_prices.extend(future.result())
        
        spot_prices = sum(spot_prices, [])
        self.log.info(f"Got {len(spot_prices)} prices for {self.region} from {self.start_time} to {self.end_time}")
        
        return spot_prices, self.new_prices
    

    def __spot_prices_it(self, ec2_client, az: str, it: str) -> list:
        '''
        Returns a list of spot instance prices for the given availability zone and time period.

        Parameters:
        - ec2_client: A boto3 EC2 client object.
        - az: A string representing the availability zone.
        - hours: An integer representing the time period in hours.

        Returns:
        - A list of dictionaries containing the spot instance prices for the given availability zone and time period.
        '''
        spot_prices = []
        for os in self.product_description:
            spot_prices.append(self.__get_spot_info(ec2_client, az, it, os))
        
        return spot_prices

    def __get_spot_info(self, ec2_client, az: str, instance_type: str, os: str) -> list:
        '''
        Returns a dictionary of spot instance information for the given region, availability zone, instance type, and operating system
        
        Parameters:
        - ec2_client: A boto3 EC2 client object.
        - az (str): Availability zone of the spot instance.
        - instance_type (str): Instance type of the spot instance.
        - os (str): Operating system of the machine.

        Returns:
        - list[tuple]: A list containing tuples for the specified spot instance. The format of the tuples is:
            - region (str): The AWS region where the spot price was observed. (e.g. us-east-1)
            - availability_zone (str): The availability zone where the spot price was observed. (e.g. us-east-1a)
            - instance_type (str): The type of EC2 instance for which the spot price was observed. (e.g. m5.large)
            - product_description (str): A description of the product associated with the spot price. (e.g. Linux/UNIX)
            - spot_price (float): The spot price observed. (e.g. 0.012345)
            - price_timestamp (datetime): The timestamp when the spot price was observed. (e.g. 2020-01-01 00:00:00)
            - retrieval_timestamp (datetime): The timestamp when the spot price data was retrieved. (e.g. 2020-01-01 00:00:00)
        '''
        si_price = []
        describe_args = {
            'InstanceTypes': [instance_type],
            'AvailabilityZone': az,
            'ProductDescriptions': [os],
            'StartTime': self.start_time,
            'EndTime': self.end_time,
            # 'MaxResults': 1000
        }
        # responses = ''
        try:
            while True:
                response = ec2_client.describe_spot_price_history(**describe_args)
                # responses += response.__str__()
                for price_info in response['SpotPriceHistory']:
                    si_price.append(format_tuple(price_info, self.region, self.start_time))
                if response['NextToken'] == "":
                    break
                else:
                    self.log.info(f"Getting next token for {instance_type}, {az}, {os}")
                describe_args['NextToken'] = response['NextToken']
            # self.log.info(responses)
        except botocore.exceptions.ClientError as e:
            self.log.error(f"Error: {e}")
            return []
        
        # si tiene mas de dos precios, quitamos el ultimo (no es del periodo que queremos)
        # si tiene menos de dos precios, no hay precios para el periodo que queremos (tomamos el anterior)
        if (len(si_price) >= 2):
            self.new_prices += len(si_price) - 1
            return si_price[:-1]
        else:
            return si_price