import logging
from typing import Any, Dict, List, Optional
import os
import boto3
from datetime import datetime
from dotenv import load_dotenv

from aws.exceptions import (
    InvalidParameterValueError,
    UnfulfillableCapacityError,
    MaxQuotaError,
    InsufficientInstanceCapacityError,
)
from models import CloudwatchMetrics, CloudwatchDimensions, CloudwatchKeyValue


class S3Manager:
    def __init__(self, region: Optional[str] = None):
        self.s3 = (
            boto3.client("s3", region_name=region) if region else boto3.client("s3")
        )

    def upload_file(self, bucket: str, key: str, data: str) -> Optional[dict]:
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

    def get_object(self, bucket: str, key: str) -> Optional[dict]:
        """
        Retrieves an object from the specified S3 bucket.

        Args:
            bucket (str): The name of the S3 bucket.
            key (str): The key (path) of the file in the S3 bucket.

        Returns:
            dict: The response from the S3 API.

        """
        self.s3.get_object(Bucket=bucket, Key=key)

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
        return response["Contents"] if "Contents" in response else []  # type: ignore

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


class CloudWatchManager:
    def __init__(self, region: Optional[str] = None):
        self.cloudwatch = (
            boto3.client("cloudwatch", region_name=region)
            if region
            else boto3.client("cloudwatch")
        )

    def put_metrics_data(self, namespace: str, metrics: CloudwatchMetrics) -> bool:
        """
        Publishes metrics data points to Amazon CloudWatch. Only "Count" unit is supported.

        Args:
            - namespace (str): The namespace for the metric data.
            - metrics (CloudwatchMetrics): A list of dictionaries containing the metric data points.

        Returns:
            - bool: True if the metric data was successfully published, False otherwise.
        """
        try:
            self.cloudwatch.put_metric_data(Namespace=namespace, MetricData=metrics)
            return True

        except Exception as error:
            logging.error(f"Failed to put metric data: {error}")
            return False

    @staticmethod
    def format_metric_data(
        key_value: CloudwatchKeyValue,
        dimensions: Optional[CloudwatchDimensions],
        timestamp: Optional[datetime] = None,
    ) -> CloudwatchMetrics:
        """
        Formats the metric data for CloudWatch.

        Args:
            - key_value (CloudwatchKeyValue): A dictionary containing the metric data points.
            - dimensions (Optional[CloudwatchDimensions]): A dictionary containing the dimensions for the metric data.
            - timestamp (Optional[datetime]): The timestamp for the metric data points. Defaults to the current time.

        Returns:
            - CloudwatchMetrics: A list of dictionaries containing the formatted metric data.
        """
        return [
            {
                "MetricName": key_metric,
                "Dimensions": [
                    {
                        "Name": key_dim,
                        "Value": value_dim,
                    }
                    for key_dim, value_dim in dimensions.items()
                ] if dimensions else [],
                "Timestamp": timestamp if timestamp else datetime.now(),
                "Value": value_metric,
                "Unit": "Count",
            }
            for key_metric, value_metric in key_value.items()
        ]


class SpotFleetManager:
    def __init__(self, region: Optional[str] = None):
        load_dotenv()

        self.IMAGE_ID = os.getenv("IMAGE_ID")
        if self.IMAGE_ID is None:
            raise BaseException("Missing IMAGE_ID env var.")

        self.TEMPLATE_SPEC_NAME = os.getenv("TEMPLATE_SPEC_NAME")
        if self.TEMPLATE_SPEC_NAME is None:
            raise BaseException("Missing TEMPLATE_SPEC_NAME env var.")

        self.ec2 = (
            boto3.client("ec2", region_name=region) if region else boto3.client("ec2")
        )
        self.region = region if region else self.ec2.meta.region_name

    @staticmethod
    def __format_instance_details(instance: dict) -> dict:
        return {
            "Timestamp": datetime.now().isoformat(),
            "InstanceIds": instance.get("InstanceIds", []),
            "InstanceType": instance.get("InstanceType", "N/A"),
            "AvailabilityZone": instance.get("LaunchTemplateAndOverrides", {})
            .get("Overrides", {})
            .get("AvailabilityZone", "N/A"),
            "Lifecycle": instance.get("Lifecycle", "N/A"),
        }

    def _get_instance_details(
        self, instances: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        instance_details = []
        for instance in instances:
            instance_type = instance.get("InstanceType")
            az = instance.get("AvailabilityZone")

            vcpus = self._get_instance_vcpus(instance_type) if instance_type else 0

            instance_details.append(
                {
                    "InstanceId": instance.get("InstanceId"),
                    "InstanceType": instance_type,
                    "AvailabilityZone": az,
                    "VCPUs": vcpus,
                    "Lifecycle": instance.get("LifecycleType"),
                }
            )

        return instance_details

    def _get_instance_vcpus(self, instance_type: str) -> int:
        response = self.ec2.describe_instance_types(InstanceTypes=[instance_type])
        return (
            response.get("InstanceTypes", [{}])[0]
            .get("VCpuInfo", {})
            .get("DefaultVCpus", 0)
        )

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
                        "LaunchTemplateName": self.TEMPLATE_SPEC_NAME,
                        "Version": "$Latest",
                    },
                    "Overrides": [
                        {
                            "ImageId": self.IMAGE_ID,
                            "InstanceType": instance_type,  # type: ignore
                            "AvailabilityZone": availability_zone,
                        }
                    ],
                }
            ],
            TagSpecifications=[{"ResourceType": "instance", "Tags": tags}],  # type: ignore
        )
        if fleet_launch_response["Errors"]:
            for error in fleet_launch_response["Errors"]:
                if "ErrorMessage" not in error:
                    raise Exception("An error occurred while creating the spot fleet.")
                if "ErrorCode" not in error:
                    raise Exception(error["ErrorMessage"])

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

        response = self.ec2.describe_instance_types(InstanceTypes=[instance_type])  # type: ignore
        vcpu_per_instance = (
            response.get("InstanceTypes", [{}])[0]
            .get("VCpuInfo", {})
            .get("DefaultVCpus", 0)
        )
        fleet_details = {
            "FleetId": fleet_launch_response["FleetId"],
            "Tags": tags,
            "FullfilledCapacity": num_spots,
            "NumVCpus": num_spots * vcpu_per_instance,
            # **self.__format_instance_details(fleet_launch_response["Instances"][0]),
            **self.__format_instance_details(
                vars(fleet_launch_response.get("Instances", [{}])[0])
            ),
        }
        return fleet_details

    def launch_spot_fleet_by_vcpus(self, target_vcpus: int) -> Dict[str, Any]:
        """
        Attempts to launch a spot fleet with the specified number of vCPUs.

        Args:
            target_vcpus (int): The target number of vCPUs for the spot fleet.

        Returns:
            dict: A dictionary containing information about the launched spot fleet,
                including how AWS allocated the instances.
        """
        try:
            tags = [
                {"Key": "Date", "Value": str(datetime.now())},
                {"Key": "TargetVCPUs", "Value": str(target_vcpus)},
                {"Key": "SpotExperiment", "Value": "True"},
            ]

            fleet_launch_response = self.ec2.create_fleet(
                Type="instant",
                TargetCapacitySpecification={
                    "TotalTargetCapacity": target_vcpus,
                    "OnDemandTargetCapacity": 0,
                    "SpotTargetCapacity": target_vcpus,
                    "DefaultTargetCapacityType": "spot",
                    "TargetCapacityUnitType": "vcpu",
                },
                SpotOptions={
                    "AllocationStrategy": "price-capacity-optimized",
                    "InstanceInterruptionBehavior": "terminate",
                },
                LaunchTemplateConfigs=[
                    {
                        "LaunchTemplateSpecification": {
                            "LaunchTemplateName": self.TEMPLATE_SPEC_NAME,
                            "Version": "$Latest",
                        },
                        "Overrides": [
                            {
                                "ImageId": self.IMAGE_ID,
                                "InstanceRequirements": {
                                    "VCpuCount": {"Min": 1},
                                    "MemoryMiB": {"Min": 0},
                                    "AllowedInstanceTypes": ["c5*", "c6i*", "c7i*"],
                                },
                            }
                        ],
                    }
                ],
                TagSpecifications=[{"ResourceType": "instance", "Tags": tags}],
            )

            # Check for errors in the response
            if "Errors" in fleet_launch_response and fleet_launch_response["Errors"]:
                error_msg = fleet_launch_response["Errors"][0]["ErrorMessage"]
                return {
                    "Error": error_msg,
                    "TargetVCPUs": target_vcpus,
                    "Status": "Failed",
                }

            # Get instance details directly from the response
            instances = fleet_launch_response.get("Instances", [])
            if not instances:
                return {
                    "Error": "No instances were launched",
                    "TargetVCPUs": target_vcpus,
                    "Status": "Failed",
                }

            instance_details = self._get_instance_details(instances)

            fleet_details = {
                "FleetId": fleet_launch_response["FleetId"],
                "Tags": tags,
                "TargetVCPUs": target_vcpus,
                "AllocatedVCPUs": sum(
                    instance["VCPUs"] for instance in instance_details
                ),
                "Instances": instance_details,
                "Status": (
                    "Partial"
                    if len(instance_details) > 0
                    else "Failed" if len(instance_details) == 0 else "Success"
                ),
            }

            return fleet_details

        except Exception as e:
            print(e)
            return {"Error": str(e), "TargetVCPUs": target_vcpus, "Status": "Failed"}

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
            "FleetId": fleet_info.get("FleetId", "N/A"),
            "ActivityStatus": fleet_info.get("ActivityStatus", "N/A"),
            "FleetState": fleet_info.get("FleetState", "N/A"),
            "FulfilledCapacity": int(fleet_info.get("FulfilledCapacity", 0)),
            "TargetCapacity": int(
                fleet_info.get("TargetCapacitySpecification", {}).get(
                    "SpotTargetCapacity", 0
                )
            ),
            # **self.__format_instance_details(response["Instances"][0]),
            **self.__format_instance_details(response.get("Instances", [{}])[0]),
            "Errors": fleet_info.get("Errors", []),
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


class AWSActionExecutor(SpotFleetManager, S3Manager, CloudWatchManager):
    def __init__(self, region: Optional[str] = None):
        SpotFleetManager.__init__(self, region)
        S3Manager.__init__(self, region)
        CloudWatchManager.__init__(self, region)
