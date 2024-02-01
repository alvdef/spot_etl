from typing import Any, Dict, List, Optional, Tuple
from logging import Logger
import asyncio
import multiprocessing
import os
import tempfile
import boto3
import botocore.exceptions
import concurrent.futures
from datetime import datetime, timedelta
import pandas as pd
from .utils import download_file, format_tuple

from packages.utils import EmptyLogger

cpu_count = os.cpu_count()
NUM_PROCESSES = None if cpu_count is None else max(cpu_count - 1, 1)


class AWSInfoRetriever:
    """
    Attributes:
    - ec2: A boto3 EC2 client object.
    - region: A string representing the region name.
    - availability_zones: A list of strings representing the availability zones in the region.
    - inst_ty_filter: A list of filters to apply when describing instance types.
    - product_description: A list of strings representing the product descriptions (operating systems) to use when describing spot prices.
    """

    FI = [
        {"Name": "supported-usage-class", "Values": ["spot"]},
        # {'Name': 'instance-type',           'Values': ['m5.2xlarge']}
    ]

    PD = [
        "Linux/UNIX",  # "Linux/UNIX (Amazon VPC)",
        "Windows",  # "Windows (Amazon VPC)"
    ]

    def __init__(
        self,
        reg: Optional[str] = None,
        logger: Logger = EmptyLogger(),
        inst_ty_filter: List[Dict] = FI,
        product_description: List[str] = PD,
    ):
        """
        Initializes a new instance of the AWSInfoRetriever class.

        Parameters:
        - logger: A logger object for logging messages.
        - reg: A string representing the region name.
        - inst_ty_filter: A list of filters to apply when describing instance types.
        """
        try:
            self.log = logger
            self.ec2 = (
                boto3.client("ec2", region_name=reg) if reg else boto3.client("ec2")
            )
            self.region = reg if reg else self.ec2.meta.region_name
            self.product_description = product_description
            self.__inst_ty_filter = inst_ty_filter
            self.__availability_zones = []
            self.__instance_types = []

        except botocore.exceptions.NoRegionError as e:
            self.log.error(
                f"Region '{reg}' is not available. Please choose a different region.",
                exc_info=True,
            )
            raise e

    @property
    def regions(self) -> list:
        return [
            region["RegionName"] for region in self.ec2.describe_regions()["Regions"]
        ]

    @property
    def availability_zones(self) -> list:
        """
        Returns a list of all availability zones for the instance's region
        """
        if not self.__availability_zones:
            self.__availability_zones = list()
            describe_args = {}
            try:
                while True:
                    response = self.ec2.describe_availability_zones(**describe_args)
                    for zone in response["AvailabilityZones"]:
                        self.__availability_zones.append(zone["ZoneName"])

                    if "NextToken" not in response or response["NextToken"] == "":
                        break
                    describe_args["NextToken"] = response["NextToken"]
            except botocore.exceptions.ClientError as e:
                self.log.error(
                    f"An error occurred while getting availability zones for region '{self.region}': {e.response['Error']['Message']}",
                    exc_info=True,
                )
                return []

        return self.__availability_zones

    @property
    def instance_types(self) -> list:
        """
        Returns a list of all spot prices for the specified instance type and operating system in the specified availability zone.
        """
        if not self.__instance_types:
            self.__instance_types = list()
            describe_args = (
                {} if not self.__inst_ty_filter else {"Filters": self.__inst_ty_filter}
            )
            try:
                while True:
                    response = self.ec2.describe_instance_types(**describe_args)
                    for instance_type in response["InstanceTypes"]:
                        self.__instance_types.append(instance_type["InstanceType"])

                    if "NextToken" not in response or response["NextToken"] == "":
                        break
                    describe_args["NextToken"] = response["NextToken"]
            except botocore.exceptions.ClientError as e:
                self.log.error(
                    f"An error occurred while getting instance types for region '{self.region}': {e.response['Error']['Message']}",
                    exc_info=True,
                )
                return []

        return self.__instance_types

    async def infer_instance_types(self, vcpu: int, mem_per_cpu: int) -> list:
        """
        Infers AWS EC2 instance types based on the specified CPU and memory requirements.
        Will take the maximum of total_mem and vcpu*mem_per_cpu to determine the memory requirement.

        Args:
        - vcpu (int): The number of virtual CPUs required.
        - mem_per_cpu (int): The memory required per CPU in MiB.

        Returns:
        - list: A list of AWS EC2 instance types that meet the specified requirements.
        """
        try:
            describe_args = {
                "ArchitectureTypes": ["i386", "x86_64", "arm64"],
                "VirtualizationTypes": ["hvm", "paravirtual"],
                "InstanceRequirements": {
                    "MemoryMiB": {"Min": 0},
                    "VCpuCount": {"Min": vcpu},
                    "MemoryGiBPerVCpu": {"Min": mem_per_cpu},
                },
            }

            instance_types = []
            while True:
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: self.ec2.get_instance_types_from_instance_requirements(
                        **describe_args
                    ),
                )
                instance_types += [
                    instance_type["InstanceType"]
                    for instance_type in response["InstanceTypes"]
                ]
                if "NextToken" not in response:
                    break

                describe_args["NextToken"] = response["NextToken"]

            return instance_types

        except Exception as e:
            raise Exception(f"An error occurred while inferring instance types: {e}")

    def get_spot_prices_hour(self, start_time: datetime) -> Tuple[list, int]:
        """
        Returns a list of the new spot prices for the last hour [start_time, start_time + 1 hour]

        Parameters:
        - start_time (datetime): The start time to collect data from.

        Returns:
        - List of tuples containing the spot prices for the specified region.
        """
        end_time = start_time + timedelta(hours=1)
        self.log.info(
            f"Getting prices for {self.region} from {start_time} to {end_time}"
        )

        try:
            spot_prices = self.__request_spot_info(
                self.ec2,
                self.instance_types,
                self.product_description,
                start_time,
                end_time,
            )
        except botocore.exceptions.ClientError as e:
            self.log.error(
                f"An error occurred while getting spot prices for region '{self.region}': {e.response['Error']['Message']}",
                exc_info=True,
            )
            return [], 0

        return spot_prices, len(spot_prices)

    def get_spot_prices(
        self, records: List[Tuple], retreival_timestamp: datetime
    ) -> List[Tuple]:
        """
        Retrieves missing spot prices for a given list of records.

        Parameters:
        - records: A list of tuples containing information about the spot prices to retrieve.
        - retreival_timestamp: The timestamp to be retrieved for the spot prices.

        Returns:
        - A list of tuples containing the retrieved spot prices and their retrieval timestamps.
        """

        def add_retrieval_timestamp(record: Tuple) -> Tuple:
            record_list = list(record)
            record_list.append(retreival_timestamp.strftime("%Y-%m-%d %H:%M:%S"))
            return tuple(record_list)

        try:
            prices = []
            with concurrent.futures.ThreadPoolExecutor() as executor:
                # reg, av_zone, instance_type, product_description, retrerival_timestamp
                futures = []
                for record in records:
                    if record[4] != retreival_timestamp:
                        raise Exception(
                            f"Incorrect retreival timestamp provided. {record[4]} vs. ret={retreival_timestamp}"
                        )

                    ec2_client = boto3.client("ec2", region_name=self.region)
                    futures += [
                        executor.submit(
                            self.__request_spot_info_missing,
                            ec2_client,
                            record[2],
                            record[3],
                            record[4],
                            self.region + record[1],
                        )
                    ]

            for future in concurrent.futures.as_completed(futures):
                if future.result() is not None:
                    prices.append(add_retrieval_timestamp(future.result()))
            return prices

        except Exception as e:
            self.log.error(
                f"An error occurred while getting missing spot prices for region '{self.region}': {e}",
                exc_info=True,
            )
            return []

    @staticmethod
    def __request_spot_info(
        ec2_client: Any,
        instance_types: List[str],
        prod_desc: List[str],
        start_time: datetime,
        end_time: datetime,
        av_zone: str | None = None,
    ) -> List[Tuple]:
        """
        Returns a list of the new spot prices for the last hour [start_time, start_time + 1 hour]

        Parameters:
        - ec2_client: A boto3 EC2 client object.
        - start_time (datetime): The start time to collect data from.
        - end_time (datetime): The end time to collect data from.

        Returns:
        - List of tuples containing the new spot prices for the specified region.
        """
        si_price = []
        describe_args = {
            "EndTime": end_time,
            "StartTime": start_time,
            "InstanceTypes": instance_types,
            "ProductDescriptions": prod_desc,
        }
        if av_zone:
            describe_args["AvailabilityZone"] = av_zone

        def date_ok(
            start_time: datetime, end_time: datetime, timestamp: datetime
        ) -> bool:
            return start_time <= timestamp < end_time

        while True:
            response = ec2_client.describe_spot_price_history(**describe_args)
            for price_info in response["SpotPriceHistory"]:
                if date_ok(start_time, end_time, price_info["Timestamp"]):
                    si_price.append(format_tuple(price_info))

            if (
                "NextToken" not in response
                or response["NextToken"] == ""
                or si_price[-1][5] < end_time.strftime("%Y-%m-%d %H:%M:%S")
            ):
                break
            describe_args["NextToken"] = response["NextToken"]

        if len(si_price) >= 2:
            return si_price[:-1]
        else:
            return []

    @staticmethod
    def __request_spot_info_missing(
        ec2_client: Any,
        instance_types: str,
        prod_desc: str,
        timestamp: datetime,
        availability_zone: str,
    ) -> Tuple[str, str, str, str, float, str] | None:
        """
        Returns a list of the new spot prices for the last hour [start_time, start_time + 1 hour]

        Parameters:
        - ec2_client: A boto3 EC2 client object.

        Returns:
        - List of tuples containing the new spot prices for the specified region.
        """
        describe_args = {
            "InstanceTypes": [instance_types],
            "ProductDescriptions": [prod_desc],
            "EndTime": timestamp,
            "AvailabilityZone": availability_zone,
        }

        # solo hacemos una iteracion. necesitamos un precio. si conseguimos más bien, sino da igual
        response = ec2_client.describe_spot_price_history(**describe_args)
        if response["SpotPriceHistory"]:
            return format_tuple(response["SpotPriceHistory"][0])
        else:
            return None

    def get_on_demand_prices(
        self, regions: Optional[List[str]], logger: Logger
    ) -> list:
        """
        Retrieves the on-demand prices for compute instances in the specified regions.

        Args:
        - regions (Optional[List[str]]): A list of regions to retrieve prices for. If not provided, prices will be retrieved for all regions.
        - logger (Logger): The logger object to log messages.

        Returns:
        - list: A list of tuples containing the region code, instance type, operating system, and price per unit for the lowest-priced compute instances.

        """
        if not regions:
            regions = self.regions

        file_names = self.__get_on_demand_files(regions, logger)
        logger.info(f"Files: {file_names}")
        result_list = []
        for file in file_names:
            logger.info(f"Starting {file}")
            df = pd.read_csv(file, low_memory=False)
            linux_variants = [
                "Linux",
                "Red Hat Enterprise Linux with HA",
                "RHEL",
                "SUSE",
                "Ubuntu Pro",
            ]
            df["Operating System"] = df["Operating System"].replace(
                linux_variants, "Linux/UNIX"
            )
            df = df[
                (df["TermType"] == "OnDemand")
                & (df["Product Family"] == "Compute Instance")
                & (df["Operating System"] != "NA")
                & (df["PricePerUnit"] > 0)
            ]
            lowest_price_rows = df.groupby(
                ["Region Code", "Instance Type", "Operating System"]
            )["PricePerUnit"].idxmin()
            result_df = df.loc[
                lowest_price_rows,
                ["Region Code", "Instance Type", "Operating System", "PricePerUnit"],
            ]

            result_list.extend(result_df.itertuples(index=False, name=None))
            logger.info(f"Finished {file}")

        return result_list

    @staticmethod
    def __get_on_demand_files(regions: List[str], logger: Logger) -> List[str]:
        client = boto3.client("pricing", region_name="us-east-1")
        paginator = client.get_paginator("list_price_lists")

        response_iterator = paginator.paginate(
            ServiceCode="AmazonEC2", EffectiveDate=datetime.now(), CurrencyCode="USD"
        )

        price_lists_data = []  # Create a list to store the data
        regions_that_appear = []

        for page in response_iterator:
            for price_list in page["PriceLists"]:
                if price_list["RegionCode"] in regions:
                    regions_that_appear.append(price_list["RegionCode"])

                price_lists_data.append(price_list)

        urls = []
        for price_list in price_lists_data:
            response = client.get_price_list_file_url(
                PriceListArn=price_list["PriceListArn"], FileFormat="CSV"
            )
            url = response["Url"]
            region = url.split("/")[-2]
            if region in regions:
                urls.append(response["Url"])

        logger.info(urls)

        if NUM_PROCESSES is None:
            num_proc = 1
        else:
            num_proc = NUM_PROCESSES if len(urls) > NUM_PROCESSES else len(urls)

        with multiprocessing.Pool(num_proc) as pool:
            temp_dir = tempfile.mkdtemp()
            logger.info(f"Downloading {len(urls)} files to {temp_dir}")
            file_paths = pool.starmap(download_file, [(url, temp_dir) for url in urls])

        logger.info("Finished downloading")
        return file_paths
