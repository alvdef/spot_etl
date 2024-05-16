from aws import AWSInfoRetriever
from database import Psycopg2DatabaseManager, SyncSpotStorage
import json


def main() -> bool:
    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        # en el caso de que alguna instancia no exista en us-east-1 usaremos en la que este
        instance_types_regions = storage.get_instance_types()

        for region, instance_types in instance_types_regions.items():
            ec2_info = AWSInfoRetriever(region=region)
            instance_details = ec2_info.describe_instance_types(instance_types)
            num_insterted = storage.insert_instance_details(instance_details)
            print(f"Inserted {num_insterted} instance details for {region}")

        return True

    except Exception as e:
        print(f"Error on main: {e}")
        return False


def lambda_handler(event, context):
    result = main()

    if result is False:
        return {
            "statusCode": 500,
            "body": json.dumps("An error occurred while processing the task"),
        }
    else:
        return {"statusCode": 200, "body": json.dumps(result)}


if __name__ == "__main__":
    if not main():
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
