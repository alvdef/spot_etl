from datetime import datetime, timezone

from aws import AWSInfoRetriever
from database import Psycopg2DatabaseManager, SyncSpotStorage


def main() -> bool:
    print(f"Starting at {datetime.now(tz=timezone.utc)}")

    try:
        Psycopg2DatabaseManager.initialize()
        storage = SyncSpotStorage()
        instance_types_regions = storage.get_instances_for_details_insertion()
        print(f"Got {len(instance_types_regions)} regions.")
        num_insertions = 0
        for region, instance_types in instance_types_regions.items():
            print(f"{region}: {instance_types}")
            ec2_info = AWSInfoRetriever(region=region)
            instance_details = ec2_info.describe_instance_types(instance_types)
            num_insterted = storage.insert_instance_details(instance_details)
            num_insertions += num_insterted
            print(
                f"{region}: {len(instance_details)} retrieved, {num_insterted} inserted"
            )

        print(f"{num_insertions} in {len(instance_types_regions)} regions")
        return True

    except Exception as e:
        print(f"Error on main: {e}")
        return False


def lambda_handler(event, context):
    result = main()
    if result is False:
        raise Exception("An error occurred while processing the task")

    return result


if __name__ == "__main__":
    if not main():
        # main returned False -> something went wrong
        exit(1)

    # everything went well
    exit(0)
