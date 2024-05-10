import json
import os
from typing import Optional, Union
import uuid
from fastapi import APIRouter, Body, Depends, HTTPException, Query

from aws import AWSInfoRetriever, AwsInfoRetrievalError
from aws.action_executor import AWSActionExecutor
from database import AsyncSpotStorage, AsyncStorageError

from models.api import InstanceArchitecture, Region
from core.dependencies import data_role, provision_post_role
from core.exceptions import (
    BAD_REQUEST_EXCEPTION,
    DATABASE_EXCEPTION,
    INTERNAL_SERVER_EXCEPTION,
)
from core.utils import ceil

# multiplier of ram in the compute instances (c*). simplifies the calc as we will always
# use the compute instances
RAM_PER_CORE = 2
PRODUCT_DESCRIPTION = "Linux/UNIX"

router = APIRouter(
    prefix="/provision",
    tags=["provision"],
    responses={404: {"description": "Not found"}},
)

BUCKET_EVENTS = os.getenv("BUCKET_EVENTS")
if BUCKET_EVENTS is None:
    raise BaseException("Missing BUCKET_EVENTS env var.")


def get_num_cpus(
    numCPU: Optional[int] = 0, numRAM: Optional[int] = 0
) -> Union[int, bool]:
    if numCPU is None and numRAM is None:
        return False
    return max(numCPU or 0, ceil(numRAM, RAM_PER_CORE) if numRAM else 0)


@router.get("/", dependencies=[Depends(data_role)])
async def build_provision_plan(
    numCPU: int = Query(None, gt=0, description="Minimum number of CPUs"),
    numRAM: int = Query(None, gt=0, description="Minimum GB of RAM memory per CPU"),
    architecture: InstanceArchitecture = Query(
        None, description="Architecture of the instance"
    ),
    region: Region = Query(Region.US_EAST_1, description="Region to provision in"),
):
    num_cpus = get_num_cpus(numCPU, numRAM)
    num_ram = num_cpus * RAM_PER_CORE
    if not num_cpus:
        raise BAD_REQUEST_EXCEPTION
    try:
        aws = AWSInfoRetriever(region.value)
        instances = await aws.infer_instance_types(1, 2, architecture, True)

        storage = AsyncSpotStorage()
        instance_types = [instance["InstanceType"] for instance in instances]
        prices = (
            await storage.get_last_spot_price(
                [region], instance_types, [PRODUCT_DESCRIPTION]
            )
            or {}
        )
        for instance in instances:
            key = (region, instance["InstanceType"], PRODUCT_DESCRIPTION)
            price = prices.get(key, None)

            instance["AvailabilityZone"] = price["av_zone"] if price else None
            instance["RequestedVCpus"] = num_cpus
            instance["RequestedRAM"] = num_ram * 1024

            instance["NumRequiredMachines"] = ceil(
                num_cpus, instance["VCpusPerMachine"]
            )
            instance["NumVCpus"] = (
                instance["VCpusPerMachine"] * instance["NumRequiredMachines"]
            )
            instance["NumRAM"] = (
                instance["RAMPerMachine"] * instance["NumRequiredMachines"]
            )

            instance["EvictionRisk"] = price["eviction_risk"] if price else None
            instance["SpotPrice"] = (
                round(price["spot_price"] * instance["NumRequiredMachines"], 4) if price else None
            )
            instance["OnDemandPrice"] = round(price["on_demand_price"] * instance["NumRequiredMachines"], 4) if price else None
            instance["SpotPricePerUnit"] = price["spot_price"] if price else None
            instance["OnDemandPricePerUnit"] = price["on_demand_price"] if price else None

        # sort instances by price
        instances = sorted(instances, key=lambda x: (x["EvictionRisk"], x["SpotPrice"]))
        return instances

    except AwsInfoRetrievalError as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION
    except AsyncStorageError as e:
        print(e)
        raise DATABASE_EXCEPTION
    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.post("/{type}", dependencies=[Depends(provision_post_role)])
async def handle_request(type: str, data: dict = Body(...)):
    if type not in ["launch", "rebalance", "eviction"]:
        raise HTTPException(status_code=400, detail="Invalid request type")

    key = f"{type}/{str(uuid.uuid4())}.json"
    aws_executor = AWSActionExecutor()
    aws_executor.upload_file(BUCKET_EVENTS, key, json.dumps(data))
    return {"message": f"{type.capitalize()} request sent"}
