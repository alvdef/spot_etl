import boto3
import botocore.exceptions
import datetime
import pytz
import concurrent.futures

# TODO: test performance: https://docs.python.org/3/library/timeit.html (copilot) check if one thread per az, it, os...
# TODO: redo docstrings

def get_regions() -> list:
    '''
    Returns a list of all available regions for the EC2 service.

    Returns:
    - A list of strings representing the names of all available regions for the EC2 service.
    '''
    return [region['RegionName'] for region in boto3.client('ec2').describe_regions()['Regions']]


class EC2RegionClient:
    """
    A class representing an EC2 region client.

    Attributes:
    - ec2: A boto3 EC2 client object.
    - region: A string representing the region name.
    - availability_zones: A list of strings representing the availability zones in the region.
    - inst_ty_filter: A list of filters to apply when describing instance types.
    - product_description: A list of strings representing the product descriptions to use when describing spot prices.
    """

    FI = [
        # {'Name': 'supported-usage-class', 
        #     'Values': ['spot']},
        # {'Name': 'instance-type',
        #     'Values': ['c4.8xlarge']}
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

    def __init__(self, reg, inst_ty_filter=FI, product_description=PD, hours=1):
        """
        Initializes a new instance of the EC2RegionClient class.

        Parameters:
        - reg: A string representing the region name.
        - inst_ty_filter: A list of filters to apply when describing instance types.
        - product_description: A list of strings representing the product descriptions (operating systems) to use when describing spot prices.
        """
        try:
            self.ec2 = boto3.client('ec2', region_name=reg)
            self.region = reg
            self.availability_zones = [zone['ZoneName'] for zone in self.ec2.describe_availability_zones()['AvailabilityZones']]
            self.inst_ty_filter = inst_ty_filter
            self.product_description = product_description
            self.start_time = None
            self.end_time = None
            
        except botocore.exceptions.NoRegionError:
            print(f"Region '{reg}' is not available. Please choose a different region.")
            raise


    @property
    def instance_types(self) -> list:
        '''
        Returns a list of all instance types for the given region
        '''
        return [instance_type['InstanceType'] for instance_type in self.ec2.describe_instance_types(Filters=self.inst_ty_filter)['InstanceTypes']]


    def spot_prices(self, hours=1) -> dict:
        '''
        Returns a dictionary of spot instance information for the given region, availability zone, instance type, and operating system.
        
        Parameters:
        - hours: An integer representing the time period in hours. It gets the spot prices "hours" ago from now. Default is 1.
        
        Returns:
        - A dictionary containing the spot instance information for the given region, availability zone, instance type, and operating system.
        '''
        reference_time = datetime.datetime.now(pytz.UTC).replace(minute=0, second=0, microsecond=0)
        self.start_time = reference_time - datetime.timedelta(hours=hours)
        self.end_time = reference_time - datetime.timedelta(hours=hours-1)
 
        spot_prices = []
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = []
            for az in self.availability_zones:
                ec2_client = boto3.client('ec2', region_name=self.region)
                future = executor.submit(self.__spot_prices_it, ec2_client, az)
                futures.append(future)

            for future in concurrent.futures.as_completed(futures):
                spot_prices.extend(future.result())

        return spot_prices


    def __spot_prices_it(self, ec2_client, az: str) -> list:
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
        for it in self.instance_types:
            for os in self.product_description:
                spot_prices.extend(self.__get_spot_info(ec2_client, az, it, os))
        
        return spot_prices

    def __get_spot_info(self, ec2_client, az: str, instance_type: str, os: str) -> dict:
        '''
        Returns a dictionary of spot instance information for the given region, availability zone, instance type, and operating system
        
        Parameters:
        - ec2_client: A boto3 EC2 client object.
        - az: A string representing the availability zone.
        - instance_type: A string representing the instance type.
        - os: A string representing the operating system.

        Returns:
        - A dictionary containing the spot instance information for the given region, availability zone, instance type, and operating system.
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
            si_price.extend(response['SpotPriceHistory'])
            
            if response['NextToken'] == "":
                break
            describe_args['NextToken'] = response['NextToken']
        
        return si_price
