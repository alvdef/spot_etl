from typing import List, Optional
import os
import boto3
from datetime import datetime

from aws.exceptions import InvalidParameterValueError, UnfulfillableCapacityError, MaxQuotaError


class S3Manager:
    def __init__(self, region: Optional[str] = None):
        self.s3 = (
            boto3.client("s3", region_name=region) if region else boto3.client("s3")
        )
    
    def upload_file(self, bucket: str, key: str, data: str) -> dict:
        self.s3.put_object(Body=data, Bucket=bucket, Key=key)
    
    def get_object(self, bucket: str, key: str) -> dict:
        self.s3.get_object(bucket, key)
    
    def download_all_objects(self, bucket: str, download_dir: str) -> List[str]:   
        files = self.list_files(bucket)
        downloaded_files = []
        for file in files:
            key = file["Key"]
            download_path = os.path.join(download_dir, key)
            self.s3.download_file(bucket, key, download_path)
            downloaded_files.append(download_path)
        
        return downloaded_files
    
    def list_files(self, bucket: str) -> List[dict]:
        response = self.s3.list_objects_v2(Bucket=bucket)
        return response["Contents"] if "Contents" in response else []
    
    def delete_file(self, bucket: str, key: str) -> None:
        self.s3.delete_object(Bucket=bucket, Key=key)

    def move_file(self, bucket: str, key:str, new_bucket: str) -> None:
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

    def create_spot_fleet(self, availability_zone: str, instance_type: str, num_spots: int) -> dict:
        TEMPLATE_SPEC_NAME = os.getenv("TEMPLATE_SPEC_NAME")
        IMAGE_ID = os.getenv("IMAGE_ID")
        if not TEMPLATE_SPEC_NAME or not IMAGE_ID:
            raise Exception("Missing environment variables")
        
        tags = [
            {"Key": "Date", "Value": str(datetime.now())},
            {
                "Key": "InstanceType",
                "Value": f"{availability_zone}_{instance_type}",
            },
            {"Key": "NumSpots", "Value": str(num_spots)},
            {"Key": "SpotExperiment", "Value": "True"},
        ]
        response = self.ec2.create_fleet(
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
        if response["Errors"]:
            for error in response["Errors"]:
                if error["ErrorCode"] == "UnfulfillableCapacity":
                    raise UnfulfillableCapacityError(error["ErrorMessage"])
                elif  error["ErrorCode"] == "MaxSpotInstanceCountExceeded":
                    raise MaxQuotaError(error["ErrorMessage"])
                elif error["ErrorCode"] == "InvalidParameterValue":
                    raise InvalidParameterValueError(error["ErrorMessage"])
                else:
                    raise Exception(f"{error['ErrorCode']}: {error['ErrorMessage']}")
        fleet_details = {
            "FleetId": response["FleetId"],
            "Tags": tags,
            **self.__format_instance_details(response["Instances"][0]),
        }
        return fleet_details

    def get_spot_fleet_status(self, fleet_ids: List[str]):
        response = self.ec2.describe_fleets(FleetIds=fleet_ids)

        fleet_info = response["Fleets"][0]
        fleet_details = {
            "FleetId": fleet_info["FleetId"],
            "ActivityStatus": fleet_info["ActivityStatus"],
            "FleetState": fleet_info["FleetState"],
            "FulfilledCapacity": int(fleet_info["FulfilledCapacity"]),
            "TargetCapacity": int(fleet_info["TargetCapacitySpecification"]["SpotTargetCapacity"]),
            **self.__format_instance_details(response["Instances"][0]),
            "Errors": fleet_info["Errors"],
        }
        return fleet_details

    def terminate_spot_fleet(self, fleet_ids: List[str]):
        response = self.ec2.delete_fleets(
            FleetIds=fleet_ids, TerminateInstances=True
        )

        termination_details = {}
        termination_details["SuccessfulFleetDeletions"] = response["SuccessfulFleetDeletions"]
        termination_details["UnsuccessfulFleetDeletions"] = response["UnsuccessfulFleetDeletions"]

        return termination_details


class AWSActionExecutor(SpotFleetManager, S3Manager):
    def __init__(self, region: Optional[str] = None):
        SpotFleetManager.__init__(self, region)
        S3Manager.__init__(self, region)
