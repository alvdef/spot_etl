import datetime
import os
import sys
from time import sleep
from dotenv import load_dotenv
from aws import (
    AWSActionExecutor,
)
import json

INSTANCE_FILTER = {
    "ArchitectureTypes": ["x86_64"],
    "VirtualizationTypes": ["hvm", "paravirtual"],
    "InstanceRequirements": {
        "VCpuCount": {"Min": 4, "Max": 96},
        "MemoryMiB": {"Min": 0},
        "AllowedInstanceTypes": ["c5*", "c6*", "c7*"],
    },
}
OS_FILTER = [
    "Linux/UNIX",
]

load_dotenv(dotenv_path="./.env")

BUCKET_NAME = os.getenv("BUCKET_POOLS")


def upload_s3(pool_info: dict):
    s3_executor = AWSActionExecutor(region="us-east-1")
    try:
        id_unico = pool_info["FleetId"]
        if BUCKET_NAME:
            s3_executor.upload_file(
                BUCKET_NAME,
                f"{id_unico}.json",
                json.dumps(pool_info),
            )
        else:
            print("ERROR: BUCKET_NAME is None", file=sys.stderr)
        return id_unico

    except Exception as e:
        print(f"ERROR uploading to s3: {e}", file=sys.stderr)
        return False


def launch_pool(region: str, num_vcpus: int):
    pool_executor = AWSActionExecutor(region=region)
    print(f"Launching pool with {num_vcpus} vcpus")
    pool_info = pool_executor.launch_spot_fleet_by_vcpus(num_vcpus)
    print(pool_info)
    upload_s3(pool_info)
    print("Uploaded to S3")
    pool_executor.terminate_spot_fleet([pool_info["FleetId"]])
    return pool_info


def main():
    for i in range(1, 4):
        region = "us-east-1"
        num_vcpus = 100

        print(f"Experiment {i}. {datetime.datetime.now()}")
        launch_pool(region, num_vcpus)
        print("Sleeping for 1 hour")
        sleep(60 * 60)  # 1 hour


if __name__ == "__main__":
    main()
