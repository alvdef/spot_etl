from typing import Optional, Union
from fastapi import APIRouter, Depends, HTTPException, Query

from aws import AWSInfoRetriever
from database import AsyncSpotStorage

from aws.exceptions import AwsInfoRetrievalError
from core.dependencies import data_role
from core.exceptions import (
    BAD_REQUEST_EXCEPTION,
    DATABASE_EXCEPTION,
    INTERNAL_SERVER_EXCEPTION,
)
from database.asyncr.app_storage import AsyncStorageError
from models.provision import InstanceArchitecture, Region

# multiplier of ram in the compute instances (c*). simplifies the calc as we will always
# use the compute instances
RAM_PER_CORE = 2
PRODUCT_DESCRIPTION = "Linux/UNIX"

router = APIRouter(
    prefix="/provision",
    tags=["provision"],
    dependencies=[Depends(data_role)],
    responses={404: {"description": "Not found"}},
)


def ceil(a: int, b: int) -> int:
    return -(-a // b)


def get_num_cpus(
    numCPU: Optional[int] = 0, numRAM: Optional[int] = 0
) -> Union[int, bool]:
    if numCPU is None and numRAM is None:
        return False
    return max(numCPU or 0, ceil(numRAM, RAM_PER_CORE) if numRAM else 0)


@router.get("/")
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
            instance["NumRequiredMachines"] = ceil(
                num_cpus, instance["VCpusPerMachine"]
            )
            instance["NumVCpus"] = (
                instance["VCpusPerMachine"] * instance["NumRequiredMachines"]
            )
            instance["NumRAM"] = (
                instance["RAMPerMachine"] * instance["NumRequiredMachines"]
            )
            instance["RequestedVCpus"] = num_cpus
            instance["RequestedRAM"] = num_ram * 1024

            key = (region, instance["InstanceType"], PRODUCT_DESCRIPTION)
            price = prices.get(key, None)
            instance["Price"] = (
                price["spot_price"] * instance["NumRequiredMachines"] if price else None
            )
            instance["AvailabilityZone"] = price["av_zone"] if price else None
            instance["PricePerUnit"] = price["spot_price"] if price else None

        # sort instances by price
        instances = sorted(instances, key=lambda x: x["Price"])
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
