import sys
import time
from aws import AWSActionExecutor, AWSInfoRetriever, UnfulfillableCapacityError
import json
from uuid import uuid4 as uuid

from aws.exceptions import InvalidParameterValueError, MaxQuotaError

INSTANCE_FILTER = [
    {
        "Name": "instance-type",
        "Values": [
            "c*"
        ]
    }
]
OS_FILTER = [
    "Linux/UNIX",
]
MAX_SPOTS = 1
REDUCE_NUM_SPOTS = 10
BUCKET_NAME = "spots-experiment"
INSTANCES = ["c6a.xlarge", "c6a.24xlarge", "c6a.2xlarge"]
# lanzar 3 iteraciones de cada uno

def launch_pool(region: str, instance_types: list = None, availability_zones: list = None):
    region_info = AWSInfoRetriever(region=region, instance_types_filter=INSTANCE_FILTER, product_description=OS_FILTER)
    pool_executor = AWSActionExecutor(region=region)
    s3_executor = AWSActionExecutor(region="us-east-1")

    availability_zones = region_info.availability_zones if availability_zones is None else availability_zones
    instance_types = region_info.instance_types if instance_types is None else instance_types
    num_pools_success = 0
    num_pools_fail = 0
    for az in availability_zones:
        print(f"LAUNCHING FOR {az}")
        for it in instance_types:
            print(f"LAUNCHING FOR {it}")        
            num_spots = MAX_SPOTS
            launched = False
            pool_info = None        
            while num_spots > 0 and not launched:
                try:
                    pool_info = pool_executor.create_spot_fleet(az, it, num_spots)
                    fleetId = pool_info["FleetId"]
                    print(f"SUCCESS: Launched spot fleet for {az} and {it} with {num_spots} instances. (id: {fleetId})")
                    launched = True
                    num_pools_success += 1

                except UnfulfillableCapacityError as e:
                    print(f"Could not launch {num_spots} instances ({az} - {it}). Reducing to {num_spots-REDUCE_NUM_SPOTS}.")
                    num_spots -= REDUCE_NUM_SPOTS
                    
                except MaxQuotaError as e:
                    print(f"ERROR Maxed available vCPU for account: {e}", file=sys.stderr)
                    num_pools_fail += 1
                    return False
                
                except InvalidParameterValueError as e:
                    # if az not supported raises this
                    print(f"ERROR invalid parameters: {e}", file=sys.stderr)
                    num_pools_fail += 1
                    return False
                
                except Exception as e:
                    print(f"ERROR creating fleet: {e}", file=sys.stderr)
                    num_pools_fail += 1
                    break
            
            if not launched:
                print(f"ERROR Could not launch any spot fleet for {az} and {it}")
            else:
                try:
                    id_unico = str(uuid())
                    s3_executor.upload_file(
                        BUCKET_NAME,
                        f"fleetLaunch/{id_unico}.json",
                        json.dumps(pool_info),
                    )
                    print(f"SUCCESS ({az} - {it}) Fleet info uploaded to s3. (id file: {id_unico})")

                except Exception as e:
                    print(f"ERROR uploading to s3: {e}", file=sys.stderr)
                    print(pool_info)
                    break

    return num_pools_success, num_pools_fail
        

                
def run_day():
    # retriever = AWSInfoRetriever()
    # regions = retriever.regions
    regions = ["us-east-1"]
    print(f"Got the following regions: {regions}")
    instance_types = ["c6a.xlarge"]

    for _ in range(8):  # Run for 24 hours with 3-hour intervals
        for region in regions:
            success, failed = launch_pool(region, instance_types=instance_types)
            print(f"SUCCESS: {success} | FAILED: {failed}")
        time.sleep(3 * 60 * 60)  # Sleep for 3 hours before the next launch

def run_once():
    regions = ["us-east-1"]
    instance_types = ["c6a.xlarge"]
    av_zones = ["us-east-1a"]
    for region in regions:
        launch_pool(region, instance_types=instance_types, availability_zones=av_zones)

if __name__ == '__main__':
    # run_once()
    run_day()
