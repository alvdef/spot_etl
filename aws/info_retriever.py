from collections import defaultdict
import csv
from operator import itemgetter
from typing import Any, Dict, List, Optional, Tuple
import asyncio
import os
import tempfile
import boto3
import botocore.exceptions
from botocore.config import Config
from datetime import datetime, timedelta, timezone
import aiohttp

from models.index import OnDemandPrice, RawSpotPrice

from .utils import format_tuple


async def download_file(session, url, directory):
    async with session.get(url) as response:
        parts = url.split("/")
        date = parts[-3]
        region = parts[-2]
        filename = os.path.join(directory, f"{date}_{region}.csv")
        with open(filename, "wb") as f_handle:
            while True:
                chunk = await response.content.read(1024)
                if not chunk:
                    break
                f_handle.write(chunk)
        print("finished", filename)
        return filename


async def download_all_files(urls, directory):
    print(f"Downloading prices for {len(urls)} regions.")
    async with aiohttp.ClientSession() as session:
        tasks = []
        for url in urls:
            task = download_file(session, url, directory)
            tasks.append(task)
        return await asyncio.gather(*tasks)


class AWSInfoRetriever:
    """
    Attributes:
    - ec2: A boto3 EC2 client object.
    - region: A string representing the region name.
    - availability_zones: A list of strings representing the availability zones in the region.
    - instance_types_filter: A list of filters to apply when describing instance types.
    - product_description: A list of strings representing the product descriptions (operating systems) to use when describing spot prices.
    """

    my_config = Config(read_timeout=30, connect_timeout=30, retries={"max_attempts": 2})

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
        region: Optional[str] = None,
        instance_types_filter=FI,
        product_description: List[str] = PD,
    ):
        """
        Initializes a new instance of the AWSInfoRetriever class.

        Parameters:
        - region: A string representing the region name.
        - instance_types_filter: A list of filters to apply when describing instance types.
        """
        try:
            self.session = boto3.Session()
            self.ec2 = (
                self.session.client("ec2", region_name=region)
                if region
                else self.session.client("ec2", region_name="us-east-1")
            )
            self.region = region if region else self.ec2.meta.region_name
            self.product_description = product_description
            self.__instance_types_filter = instance_types_filter
            self.__availability_zones: Dict[str, str] = {}
            self.__instance_types: List[str] = []

        except botocore.exceptions.NoRegionError as e:
            print(
                f"Region '{region}' is not available. Please choose a different region."
            )
            raise e

    @property
    def regions(self) -> list:
        return [
            region["RegionName"]
            for region in self.ec2.describe_regions()["Regions"]
            if "RegionName" in region
        ]

    @property
    def availability_zones(self) -> List[str]:
        """
        Returns a list of all availability zones for the instance's region
        """
        if not self.__availability_zones:
            self.__availability_zones = dict()
            describe_args = {}
            try:
                while True:
                    response = self.ec2.describe_availability_zones(**describe_args)
                    self.__availability_zones.update(
                        {
                            zone["ZoneName"]: zone["ZoneId"]
                            for zone in response["AvailabilityZones"]
                            if "ZoneName" in zone and "ZoneId" in zone
                        }
                    )
                    if "NextToken" not in response or response["NextToken"] == "":
                        break
                    describe_args["NextToken"] = response["NextToken"]
            except botocore.exceptions.ClientError as e:
                if "Error" in e.response and "Message" in e.response["Error"]:
                    msg = e.response["Error"]["Message"]
                else:
                    msg = "No message provided"
                print(
                    f"An error occurred while getting availability zones for region '{self.region}': {msg}."
                )
                return []

        return list(self.__availability_zones.keys())

    def get_availability_zones_ids(self) -> Dict[str, str]:
        """
        Returns a dictionary of availability zone names and their corresponding IDs.
        """
        # If availability zones have not been fetched yet, fetch them
        if not self.__availability_zones:
            self.availability_zones

        return self.__availability_zones

    @property
    def instance_types(self) -> List[str]:
        """
        Returns a list of all spot prices for the specified instance type and operating system in the specified availability zone.
        """
        if not self.__instance_types:
            self.__instance_types = list()
            describe_args = (
                {"DryRun": False}
                if not self.__instance_types_filter
                else {"DryRun": False, "Filters": self.__instance_types_filter}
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
                error_message = e.response.get("Error", {}).get(
                    "Message", "No message provided"
                )
                print(
                    f"An error occurred while getting instance types for region '{self.region}': {error_message}"
                )
                return []

        return self.__instance_types

    async def infer_instance_types(
        self,
        vcpu: int,
        mem_per_cpu: int,
        architecture: str,
        compute_optimized: bool = False,
    ) -> list:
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
            if compute_optimized:
                describe_args["InstanceRequirements"]["AllowedInstanceTypes"] = ["c*"]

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
                    if "InstanceType" in instance_type
                ]
                if "NextToken" not in response:
                    break
                describe_args["NextToken"] = response["NextToken"]

        except Exception as e:
            raise Exception(f"An error occurred while inferring instance types: {e}")

        return instance_types

    def describe_instance_types(self, instance_types: List[str]) -> Dict[str, Dict]:
        info_instance_types = {}
        chunk_size = 100
        for i in range(0, len(instance_types), chunk_size):
            chunk = instance_types[i : i + chunk_size]
            try:
                response = self.ec2.describe_instance_types(InstanceTypes=chunk)
                info_instance_types.update(
                    {
                        instance_type.get("InstanceType", "N/A"): {
                            "VCpusPerMachine": instance_type.get("VCpuInfo", {}).get(
                                "DefaultVCpus", None
                            ),
                            "RAMPerMachine": instance_type.get("MemoryInfo", {}).get(
                                "SizeInMiB", None
                            ),
                            "Architectures": instance_type.get("ProcessorInfo", {}).get(
                                "SupportedArchitectures", None
                            ),
                            "Manufacturer": instance_type.get("ProcessorInfo", {}).get(
                                "Manufacturer", None
                            ),
                        }
                        for instance_type in response["InstanceTypes"]
                    }
                )

            except Exception as e:
                raise e

        return info_instance_types

    def get_spot_prices_hour(self, start_time: datetime) -> List[RawSpotPrice]:
        """
        Returns a list of the new spot prices for the last hour [start_time, start_time + 1 hour]

        Parameters:
        - start_time (datetime): The start time to collect data from.

        Returns:
        - List of tuples containing the spot prices for the specified region.
        """
        end_time = start_time + timedelta(hours=1)
        try:
            availability_zones_ids = self.get_availability_zones_ids()
            spot_prices = self.__request_spot_info(
                self.ec2,
                self.instance_types,
                self.product_description,
                start_time,
                end_time,
                availability_zones_ids,
            )
        except botocore.exceptions.ClientError as e:
            print(
                f"An error occurred while getting spot prices for region '{self.region}': {e.response['Error']['Message']}"
            )
            return []

        return spot_prices

    @staticmethod
    def __request_spot_info(
        ec2_client: Any,
        instance_types: List[str],
        prod_desc: List[str],
        start_time: datetime,
        end_time: datetime,
        availability_zones_ids: Dict[str, str],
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
                    si_price.append(format_tuple(price_info, availability_zones_ids))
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

    def fetch_on_demand_prices(
        self, regions: Optional[List[str]]
    ) -> List[OnDemandPrice]:
        """
        Retrieves the on-demand prices for compute instances in the specified regions.

        Args:
        - regions (Optional[List[str]]): A list of regions to retrieve prices for. If not provided, prices will be retrieved for all regions.
        -  (): The  object to log messages.

        Returns:
        - list: A list of tuples containing the region code, instance type, operating system, and price per unit for the lowest-priced compute instances.

        """
        # print("TODO: REVIEW IMPLEMENTATION")
        # pass
        if not regions:
            regions = self.regions

        file_names = self.__get_on_demand_files(regions)
        print(f"Files: {file_names}")
        linux_variants = [
            "Linux",
            "Red Hat Enterprise Linux with HA",
            "RHEL",
            "SUSE",
            "Ubuntu Pro",
        ]
        result_list = []
        for file in file_names:
            with open(file, "r") as f:
                for _ in range(5):  # Skip the first 5 lines
                    next(f)
                reader = csv.DictReader(f)
                data = [
                    (
                        {**row, "Operating System": "Linux/UNIX"}
                        if row["Operating System"] in linux_variants
                        else row
                    )
                    for row in reader
                    if row["TermType"] == "OnDemand"
                    and row["Product Family"]
                    in ["Compute Instance", "Compute Instance (bare metal)"]
                    and row["Operating System"] != "NA"
                    and row["CapacityStatus"] == "Used"
                    and row["License Model"] == "No License required"
                    and row["Pre Installed S/W"] == "NA"
                    and row["Tenancy"] == "Shared"
                    and float(row["PricePerUnit"]) > 0
                ]

            grouped_data = defaultdict(list)
            for row in data:
                if not all(
                    key in row
                    for key in ["Region Code", "Instance Type", "Operating System"]
                ):
                    print(f"Missing keys in row: {row}")
                    continue

                grouped_data[
                    (
                        row["Region Code"],
                        row["Instance Type"],
                        row["Operating System"],
                    )
                ].append(row)

            # Find the row with the minimum 'PricePerUnit' for each group
            for _, group in grouped_data.items():
                min_price_row = min(group, key=itemgetter("PricePerUnit"))
                result_list.append(
                    (
                        min_price_row["Region Code"],
                        min_price_row["Instance Type"],
                        min_price_row["Operating System"],
                        min_price_row["PricePerUnit"],
                    )
                )
        return result_list

    @staticmethod
    def __get_on_demand_files(regions: List[str]) -> List[str]:
        client = boto3.client("pricing", region_name="us-east-1")
        paginator = client.get_paginator("list_price_lists")

        response_iterator = paginator.paginate(
            ServiceCode="AmazonEC2",
            EffectiveDate=datetime.now(tz=timezone.utc),
            CurrencyCode="USD",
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

        temp_dir = tempfile.mkdtemp()
        file_paths = asyncio.run(download_all_files(urls, temp_dir))

        return file_paths
