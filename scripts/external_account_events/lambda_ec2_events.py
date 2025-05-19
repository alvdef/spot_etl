import logging
import os
from typing import Optional, Tuple
import boto3
from uuid import uuid4 as uuid
from botocore.exceptions import ClientError
from datetime import datetime
from json import JSONEncoder
import json


class DateTimeEncoder(JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return JSONEncoder.default(self, obj)


logger = logging.getLogger()
logger.setLevel(logging.INFO)

BUCKET_NAME = os.environ.get("BUCKET_NAME", "urv-spots-experiment")

EVENTS_DICT = {
    "EC2 Fleet State Change": "stateChange",
    "EC2 Fleet Information": "fleetInfo",
    "EC2 Fleet Error": "fleetError",
    "EC2 Instance State-change Notification": "stateChange",
    "EC2 Spot Instance Interruption Warning": "spotInterruption",
    "EC2 Spot Instance Rebalance Recommendation": "rebalanceRecommendation",
}


def upload_to_s3(data: dict, key: str) -> None:
    """
    Upload JSON data to S3 bucket.

    Args:
    - data: Dictionary to be uploaded as JSON
    - key: S3 object key
    """
    s3_client = boto3.client("s3")
    try:
        s3_client.put_object(
            Bucket=BUCKET_NAME,
            Key=key,
            Body=json.dumps(data, cls=DateTimeEncoder),
        )
        logger.info(f"Successfully uploaded data to {BUCKET_NAME}/{key}")
    except ClientError as e:
        logger.error(f"Error uploading to S3: {e}")
        raise


def get_instance_info(instance_id: str) -> Optional[dict]:
    """
    Retrieve EC2 instance information.

    Args:
    - instance_id (str): EC2 instance ID

    Returns:
    - (dict) instance information
    """
    ec2_client = boto3.client("ec2")
    try:
        response = ec2_client.describe_instances(InstanceIds=[instance_id])
        if not response["Reservations"]:
            logger.warning(f"No instances found for ID: {instance_id}")
            return None

        instance_info = response["Reservations"][0]["Instances"][0]
        av_zone = ec2_client.describe_availability_zones(
            ZoneNames=[instance_info["Placement"]["AvailabilityZone"]]
        )["AvailabilityZones"][0]["ZoneId"]
        instance_info["AvailabilityZoneId"] = av_zone

        return instance_info

    except ClientError as e:
        logger.error(f"Error describing instance {instance_id}: {e}")
        return None


def get_fleet_info(fleet_id: str) -> Optional[dict]:
    """
    Retrieve EC2 fleet information.

    Args:
    - fleet_id (str): EC2 fleet ID

    Returns:
    - (dict) fleet information
    """
    ec2client = boto3.client("ec2")
    try:
        describe_fleet = ec2client.describe_fleets(
            FleetIds=[fleet_id],
        )
        if not describe_fleet["Fleets"]:
            logger.warning("No fleet found matching the filter.")
            return None
        return describe_fleet["Fleets"][0]
    except ClientError as e:
        logger.error(f"Unable to describe fleet for fleet {fleet_id}: {e}")
        return None


def get_fleet_instances(fleet_id: str) -> Optional[list]:
    """
    Retrieve EC2 fleet instances information.

    Args:
    - fleet_id (str): EC2 fleet ID

    Returns:
    - (dict) fleet instances information
    """
    ec2client = boto3.client("ec2")
    instances = []
    next_token = ""
    logger.info("in get fleet instances")
    try:
        while True:
            response = ec2client.describe_fleet_instances(
                FleetId=fleet_id, MaxResults=1000, NextToken=next_token
            )
            instances.extend(response["ActiveInstances"])
            next_token = response.get("NextToken", None)
            if not next_token:
                break

    except ClientError as e:
        logger.error(f"Unable to describe fleet instances for fleet {fleet_id}: {e}")
        return None

    return instances


def get_event_type(event: dict) -> Tuple[str, str, Optional[str]]:
    """
    Get the event type based on the provided event.
    Extracts the resource type (from the source parameter), event name (from the detail-type parameter),
    and event subtype (from the detail or sub-type parameter if available).

    Args:
    - event: The event dictionary.

    Returns:
    - (tuple) containing the resource type, event name, and event subtype.

    Raises:
        ValueError: If the resource type or event type is not supported.
    """
    resource_type = event.get("source").split(".")[1]  # type: ignore
    if resource_type == "ec2":
        resource = "instance"
    elif resource_type == "ec2fleet":
        resource = "fleet"
    else:
        raise ValueError("Resource type not supported")

    # Small string containing the event definition
    event_detail: str = event.get("detail-type", "")
    event_name = EVENTS_DICT.get(event_detail, None)
    if event_name is None:
        raise ValueError("Event type not supported")

    state_key = "state" if resource == "instance" else "sub-type"
    event_state = event.get("detail", {}).get(
        state_key
    )  # will be null for rebalance and interruption
    if event_state is not None and event_name == "stateChange":
        event_subtype = (
            event_state.replace("-", " ").replace("_", " ").title().replace(" ", "")
        )
        event_subtype = event_subtype[0].lower() + event_subtype[1:]
    else:
        event_subtype = event_state

    return resource, event_name, event_subtype


def create_event_info(
    event: dict, resource: str, event_type: str, event_subtype: Optional[str]
) -> dict:
    """
    Create event information dictionary based on the provided parameters.

    Args:
    - event (dict): The event dictionary containing information about the event.
    - resource (str): The resource associated with the event.
    - event_type (str): The type of the event.
    - event_subtype (str): The subtype of the event.

    Returns:
    - (dict) the event information dictionary.

    """
    id_resource = event.get("resources")[0].split(":")[-1].split("/")[-1]  # type: ignore
    info = {
        "resource": resource,
        "id": id_resource,
        "account": event.get("account"),
        "time": event.get("time"),
        "region": event.get("region"),
        "event_type": event_type,
        "event_subtype": event_subtype,
    }
    if event_subtype == "submitted":  # fleet
        info["info"] = get_fleet_info(id_resource)
    elif event_subtype == "running":  # instance
        info["info"] = get_instance_info(id_resource)
    elif event_subtype == "active":  # fleet instances
        info["info"] = get_fleet_instances(id_resource)

    if event_type == "fleetError" or event_type == "fleetInfo":
        info["description"] = event.get("detail", {}).get("description")

    return info


def lambda_handler(event: dict, context: object) -> dict:
    try:
        logger.info(f"RECEIVED EVENT: {json.dumps(event)}")
        resource, event_type, event_subtype = get_event_type(event)
        logger.info(f"PROCESSING EVENT {resource} - {event_type}")

        # instance > pending push the instance details
        # resource (instance, fleet), id, account, time, region, event_type, event_subtype, info(only first event)
        # get id from arn
        info = create_event_info(event, resource, event_type, event_subtype)

        # upload info to s3
        key = (
            f"{resource}/{event_type}/_{info['id']}{str(uuid())}.json"
            if event_type != "stateChange"
            else f"{resource}/{event_subtype}/{info['id']}_{str(uuid())}.json"
        )
        upload_to_s3(info, key)

        return {"statusCode": 200, "body": json.dumps("Event processed successfully")}

    except Exception as e:
        logger.error(f"Error processing event: {e}")
        return {"statusCode": 500, "body": json.dumps("Error processing event")}
