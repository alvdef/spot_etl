"""
This module contains classes and functions for collecting data from AWS EC2 instances.
"""

import boto3
import botocore.exceptions
import datetime
import pytz
import concurrent.futures


def get_regions() -> list:
    '''
    Returns a list of all available regions for the EC2 service.

    Returns:
    - A list of strings representing the names of all available regions for the EC2 service.
    '''
    return [region['RegionName'] for region in boto3.client('ec2').describe_regions()['Regions']]


def format_tuple(price: dict, region: str, start_time: datetime.datetime) -> tuple:
    """
    Formats the response from describe_spot_price_history into a tuple.

    Parameters:
    - price (dict): A dictionary containing the spot price information.
    - region (str): A string representing the region name.
    - start_time (datetime.datetime): A datetime object representing the start time of the spot price history.

    Returns:
    - A tuple containing the formatted spot instance information.
    """
    return (
        region,
        price['AvailabilityZone'][-1],
        price['InstanceType'],
        price['ProductDescription'],
        price['SpotPrice'],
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
        # {'Name': 'supported-usage-class', 'Values': ['spot']},
        # {'Name': 'instance-type',         'Values': ['c4.8xlarge']}
    ]

    PD = [
        "Linux/UNIX",
        "Red Hat Enterprise Linux",
        "SUSE Linux",
        "Windows",
        # "Linux/UNIX (Amazon VPC)",
        # "Red Hat Enterprise Linux (Amazon VPC)",
        # "SUSE Linux (Amazon VPC)",
        # "Windows (Amazon VPC)"
    ]
         

    def __init__(self, logger, reg: str, inst_ty_filter=FI, product_description=PD):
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
            self.availability_zones = [zone['ZoneName'] for zone in self.ec2.describe_availability_zones()['AvailabilityZones']]
            self.inst_ty_filter = inst_ty_filter
            self.product_description = product_description
            
            # self.log.info(f"Initialized EC2 client for region '{reg}'")
            
        except botocore.exceptions.NoRegionError:
            self.log.error(f"Region '{reg}' is not available. Please choose a different region.", exc_info=True)
            exit(1)


    @property
    def instance_types(self) -> list:
        '''
        Returns a list of all instance types for the instance's region
        '''
        return [instance_type['InstanceType'] for instance_type in self.ec2.describe_instance_types(Filters=self.inst_ty_filter)['InstanceTypes']]

    
    def spot_prices(self, hours: int) -> list:
        '''
        Returns a list with every spot price for the region.
        
        Parameters:
        - hours (int): Time period in hours. It gets the spot prices "hours" ago from now.
        
        Returns:
        - List of tuples containing the spot prices for the specified region.
        '''
        current_time = datetime.datetime.now(pytz.UTC).replace(minute=0, second=0, microsecond=0)
        self.start_time = current_time - datetime.timedelta(hours=hours)
        self.end_time = current_time - datetime.timedelta(hours=hours-1)
        self.log.info(f"Getting prices for {self.region} from {self.start_time} to {self.end_time}")

        spot_prices = []
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = []
            for az in self.availability_zones:
                for it in self.instance_types:
                    ec2_client = boto3.client('ec2', region_name=self.region)
                    future = executor.submit(self.__spot_prices_it, ec2_client, az, it)
                    futures.append(future)
                        
            for future in concurrent.futures.as_completed(futures):
                spot_prices.extend(future.result())
        
        spot_prices = sum(spot_prices, [])
        self.log.info(f"Got {len(spot_prices)} prices for {self.region} from {self.start_time} to {self.end_time}")
        
        return spot_prices
    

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
        - instance_type (str): 
        - os: A string representing the operating system.

        Returns:
        - A list containing tuples for the specified spot instance.
        '''
        si_price = []
        describe_args = {
            'InstanceTypes': [instance_type],
            'AvailabilityZone': az,
            'ProductDescriptions': [os],
            'StartTime': self.start_time,
            'EndTime': self.end_time
        }
        while True:        
            response = ec2_client.describe_spot_price_history(**describe_args)
            # response = ec2_client.describe_spot_price_history() devuelve NextToken, en las otras no
            # print(response['NextToken'])
            
            for price_info in response['SpotPriceHistory']:
                si_price.append(format_tuple(price_info, self.region, self.start_time))
                
            if response['NextToken'] == "":
                break
            describe_args['NextToken'] = response['NextToken']
        
        # si tiene mas de dos precios, quitamos el ultimo (no es del periodo que queremos)
        # si tiene menos de dos precios, no hay precios para el periodo que queremos (tomamos el anterior)
        if (len(si_price) >= 2):
            return si_price[:-1]
        else:
            return si_price