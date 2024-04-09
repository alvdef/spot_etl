from datetime import datetime
import json
import boto3
from uuid import uuid4 as uuid

BUCKET_NAME = "spots-experiment"

def describe_instance(instance_id):
    try:
        ec2client = boto3.client("ec2", "us-east-1")
        describe_instances = ec2client.describe_instances(
            InstanceIds=[instance_id],
            Filters=[
                {
                    "Name": "tag:SpotExperiment",
                    "Values": ["True"],
                }
            ],
        )
        
        if not describe_instances["Reservations"]:
            print("No instances found matching the filter.")
            return None
        
    except Exception as e:
        print("Unable to describe instance for instance id:", instance_id)
        print(e)
        return None
    
    instance_complete_info = describe_instances["Reservations"][0]["Instances"][0]
    return instance_complete_info

def get_bucket_key(event_detail):
    event_name = event_detail.get("detail-type")
    event_state = event_detail.get("detail", {}).get("state")

    if event_name == "EC2 Spot Instance Interruption Warning":
        return "spotInterruption"
    elif event_name == "EC2 Instance Rebalance Recommendation":
        return "rebalanceRecommendation"
    elif event_name == "EC2 Instance State-change Notification":
        if event_state == "running":
            return "instanceStarted"
        elif event_state == "shutting-down":
            return "instanceTerminated"
        else:
            return None
    return None

def create_instance_details(event, bucket_key, instance_complete_info):
    instance_id = event.get("detail", {}).get("instance-id")
    instance_action = event.get("detail", {}).get("instance-action")
    
    return {
        "InstanceId": instance_id,
        "InstanceAction": instance_action,
        "Timestamp": datetime.now().isoformat(),
        "Event": bucket_key,
        "InstanceType": instance_complete_info["InstanceType"],
        "AvailabilityZone": instance_complete_info["Placement"]["AvailabilityZone"],
        "Tags": {tag['Key']: tag['Value'] for tag in instance_complete_info["Tags"]},
    }

def upload_to_s3(instance_details, bucket_key, id_unico):
    try:
        s3client = boto3.client("s3")
        s3client.put_object(
            Bucket=BUCKET_NAME,
            Key=f"{bucket_key}/{id_unico}.json",
            Body=json.dumps(instance_details),
        )
        return True
    except Exception as e:
        print("No action being taken. Unable to put object in S3")
        print(e)
        return False

def process_event(event):
    event_name = event.get("detail-type")
    print(f"PROCESSING EVENT TYPE {event_name}")
    
    instance_id = event["detail"]["instance-id"]
    instance_complete_info = describe_instance(instance_id)
    
    if instance_complete_info is None:
        return
    
    bucket_key = get_bucket_key(event)
    
    if bucket_key is None:
        print("Event type not recognized")
        return
    
    instance_details = create_instance_details(event, bucket_key, instance_complete_info)
    
    print(instance_details)
    
    id_unico = str(uuid())
    
    if upload_to_s3(instance_details, bucket_key, id_unico):
        print("Uploaded object to S3")
    else:
        print("No action being taken. Unable to put object in S3")

def lambda_handler(event, context):
    process_event(event)
    return
