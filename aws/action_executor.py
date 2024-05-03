from typing import List, Optional
import os
import boto3
from datetime import datetime

from aws.exceptions import (
    InvalidParameterValueError,
    UnfulfillableCapacityError,
    MaxQuotaError,
    InsufficientInstanceCapacityError,
)

IMAGE_ID = "ami-06a73b48ce8100469"
TEMPLATE_SPEC_NAME = "spot-stress-test"


class S3Manager:
    def __init__(self, region: Optional[str] = None):
        self.s3 = (
            boto3.client("s3", region_name=region) if region else boto3.client("s3")
        )

    def upload_file(self, bucket: str, key: str, data: str) -> dict:
        """
        Uploads a file to the specified S3 bucket.

        Args:
            bucket (str): The name of the S3 bucket.
            key (str): The key (path) of the file in the S3 bucket.
            data (str): The data to be uploaded.

        Returns:
            dict: The response from the S3 API.

        """
        self.s3.put_object(Body=data, Bucket=bucket, Key=key)

    def get_object(self, bucket: str, key: str) -> dict:
        """
        Retrieves an object from the specified S3 bucket.

        Args:
            bucket (str): The name of the S3 bucket.
            key (str): The key (path) of the file in the S3 bucket.

        Returns:
            dict: The response from the S3 API.

        """
        self.s3.get_object(bucket, key)

    def download_all_objects(self, bucket: str, download_dir: str) -> List[str]:
        """
        Downloads all objects from the specified S3 bucket to a local directory.

        Args:
            bucket (str): The name of the S3 bucket.
            download_dir (str): The local directory to download the objects to.

        Returns:
            List[str]: A list of downloaded file paths.

        """
        files = self.list_files(bucket)
        downloaded_files = []
        for file in files:
            key = file["Key"]
            download_path = os.path.join(download_dir, key)
            self.s3.download_file(bucket, key, download_path)
            downloaded_files.append(download_path)

        return downloaded_files

    def list_files(self, bucket: str) -> List[dict]:
        """
        Lists all files in the specified S3 bucket.

        Args:
            bucket (str): The name of the S3 bucket.

        Returns:
            List[dict]: A list of file objects.

        """
        response = self.s3.list_objects_v2(Bucket=bucket)
        return response["Contents"] if "Contents" in response else []

    def delete_file(self, bucket: str, key: str) -> None:
        """
        Deletes a file from the specified S3 bucket.

        Args:
            bucket (str): The name of the S3 bucket.
            key (str): The key (path) of the file in the S3 bucket.

        """
        self.s3.delete_object(Bucket=bucket, Key=key)

    def move_file(self, bucket: str, key: str, new_bucket: str) -> None:
        """
        Moves a file from one S3 bucket to another.

        Args:
            bucket (str): The name of the source S3 bucket.
            key (str): The key (path) of the file in the source S3 bucket.
            new_bucket (str): The name of the destination S3 bucket.

        """
        self.s3.copy_object(
            Bucket=new_bucket,
            Key=key,
            CopySource={"Bucket": bucket, "Key": key},
        )
        self.delete_file(bucket, key)


class SpotFleetManager:
    def __init__(self, region: Optional[str] = None):
        self.ec2 = (
            boto3.client("ec2", region_name=region) if region else boto3.client("ec2")
        )
        self.region = region if region else self.ec2.meta.region_name

    @staticmethod
    def __format_instance_details(instance: dict) -> dict:
        return {
            "Timestamp": datetime.now().isoformat(),
            "InstanceIds": instance["InstanceIds"],
            "InstanceType": instance["InstanceType"],
            "AvailabilityZone": instance["LaunchTemplateAndOverrides"]["Overrides"][
                "AvailabilityZone"
            ],
            "Lifecycle": instance["Lifecycle"],
        }

    def create_spot_fleet(
        self, availability_zone: str, instance_type: str, num_spots: int
    ) -> dict:
        """
        Launches a spot fleet with the specified region, instance type, and availability zone.

        Args:
            availability_zone (str): A availability zone where the spot fleet will be launched.
            instance_type (str): A list of instance types to be used in the spot fleet.
            num_spots (int): The number of spot instances to launch.

        Returns:
            dict: A dictionary containing information about the launched spot fleet: FleetId, Tags, FullfilledCapacity,
            NumVCpus, InstanceIds, InstanceType, AvailabilityZone, and Lifecycle.

        Raises:
            UnfulfillableCapacityError: If there is not enough available capacity for the specified instance type.
            InsufficientInstanceCapacityError: If there is not enough available capacity for the specified instance type.
            MaxQuotaError: If the maximum available vCPU quota for the account has been reached.
            InvalidParameterValueError: If the provided parameters are invalid.
            Exception: If an error occurs while creating the spot fleet.
        """
        tags = [
            {"Key": "Date", "Value": str(datetime.now())},
            {
                "Key": "InstanceType",
                "Value": f"{availability_zone}_{instance_type}",
            },
            {"Key": "NumSpots", "Value": str(num_spots)},
            {"Key": "SpotExperiment", "Value": "True"},
        ]

        fleet_launch_response = self.ec2.create_fleet(
            Type="instant",
            TargetCapacitySpecification={
                "TotalTargetCapacity": num_spots,
                "OnDemandTargetCapacity": 0,
                "SpotTargetCapacity": num_spots,
                "DefaultTargetCapacityType": "spot",
            },
            SpotOptions={
                "SingleInstanceType": True,
                "SingleAvailabilityZone": True,
                "InstanceInterruptionBehavior": "terminate",
                "MinTargetCapacity": num_spots,
            },
            LaunchTemplateConfigs=[
                {
                    "LaunchTemplateSpecification": {
                        "LaunchTemplateName": TEMPLATE_SPEC_NAME,
                        "Version": "$Latest",
                    },
                    "Overrides": [
                        {
                            "ImageId": IMAGE_ID,
                            "InstanceType": instance_type,
                            "AvailabilityZone": availability_zone,
                        }
                    ],
                }
            ],
            TagSpecifications=[{"ResourceType": "instance", "Tags": tags}],
        )
        if fleet_launch_response["Errors"]:
            for error in fleet_launch_response["Errors"]:
                if error["ErrorCode"] == "UnfulfillableCapacity":
                    raise UnfulfillableCapacityError(error["ErrorMessage"])

                if error["ErrorCode"] == "InsufficientInstanceCapacity":
                    raise InsufficientInstanceCapacityError(error["ErrorMessage"])

                elif error["ErrorCode"] == "MaxSpotInstanceCountExceeded":
                    raise MaxQuotaError(error["ErrorMessage"])

                elif error["ErrorCode"] == "InvalidParameterValue":
                    raise InvalidParameterValueError(error["ErrorMessage"])
                else:
                    print(error["ErrorCode"])
                    raise Exception(f"{error['ErrorCode']}: {error['ErrorMessage']}")

        vcpu_per_instance = self.ec2.describe_instance_types(
            InstanceTypes=[instance_type]
        )["InstanceTypes"][0]["VCpuInfo"]["DefaultVCpus"]
        fleet_details = {
            "FleetId": fleet_launch_response["FleetId"],
            "Tags": tags,
            "FullfilledCapacity": num_spots,
            "NumVCpus": num_spots * vcpu_per_instance,
            **self.__format_instance_details(fleet_launch_response["Instances"][0]),
        }
        return fleet_details

    def get_spot_fleet_status(self, fleet_ids: List[str]) -> dict:
        """
        Retrieves the status of a Spot Fleet.

        Args:
            fleet_ids (List[str]): A list of Spot Fleet IDs.

        Returns:
            dict: A dictionary containing the fleet details, including FleetId, ActivityStatus,
                    FleetState, FulfilledCapacity, TargetCapacity, instance details, and Errors.
        """
        response = self.ec2.describe_fleets(FleetIds=fleet_ids)

        fleet_info = response["Fleets"][0]
        fleet_details = {
            "FleetId": fleet_info["FleetId"],
            "ActivityStatus": fleet_info["ActivityStatus"],
            "FleetState": fleet_info["FleetState"],
            "FulfilledCapacity": int(fleet_info["FulfilledCapacity"]),
            "TargetCapacity": int(
                fleet_info["TargetCapacitySpecification"]["SpotTargetCapacity"]
            ),
            **self.__format_instance_details(response["Instances"][0]),
            "Errors": fleet_info["Errors"],
        }
        return fleet_details

    def terminate_spot_fleet(self, fleet_ids: List[str]) -> dict:
        """
        Terminates the specified spot fleet.

        Args:
            fleet_ids (List[str]): A list of fleet IDs to terminate.

        Returns:
            dict: A dictionary containing the details of the fleet termination.
                The dictionary has two keys:
                - "SuccessfulFleetDeletions": A list of successful fleet deletions.
                - "UnsuccessfulFleetDeletions": A list of unsuccessful fleet deletions.
        """
        response = self.ec2.delete_fleets(FleetIds=fleet_ids, TerminateInstances=True)

        termination_details = {}
        termination_details["SuccessfulFleetDeletions"] = response[
            "SuccessfulFleetDeletions"
        ]
        termination_details["UnsuccessfulFleetDeletions"] = response[
            "UnsuccessfulFleetDeletions"
        ]

        return termination_details


class AWSActionExecutor(SpotFleetManager, S3Manager):
    def __init__(self, region: Optional[str] = None):
        SpotFleetManager.__init__(self, region)
        S3Manager.__init__(self, region)
