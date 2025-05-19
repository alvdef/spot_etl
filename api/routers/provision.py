from datetime import datetime
from fnmatch import fnmatch
import json
import os
from typing import List, Optional, Union
import uuid
from dotenv import load_dotenv
from fastapi import APIRouter, Body, Depends, HTTPException, Query

from aws import AWSInfoRetriever, AwsInfoRetrievalError, AWSActionExecutor
from database import AsyncSpotStorage, AsyncStorageError

from models.api import (
    InstanceArchitecture,
    Region,
    ProvisionPlan,
    EventType,
    ProvisionInstanceOrderCriteria,
    ProductDescription,
    InstanceTypesProvision,
)
from core.dependencies import data_role, provision_post_role
from core.exceptions import (
    BAD_REQUEST_EXCEPTION,
    DATABASE_EXCEPTION,
    INTERNAL_SERVER_EXCEPTION,
)
from core.utils import ceil

# multiplier of ram in the compute instances (c*). simplifies the calc as we will always
# use the compute instances
RAM_PER_CORE = 2048
PRODUCT_DESCRIPTION = "Linux/UNIX"

router = APIRouter(
    prefix="/provision",
    tags=["provision"],
    responses={404: {"description": "Not found"}},
)

load_dotenv()
BUCKET_EVENTS = os.getenv("BUCKET_EVENTS")
if BUCKET_EVENTS is None:
    raise BaseException("Missing BUCKET_EVENTS env var.")


def get_num_cpus(
    numCPU: Optional[int] = 0, numRAM: Optional[int] = 0
) -> Union[int, bool]:
    if numCPU is None and numRAM is None:
        return False
    return max(numCPU or 0, ceil(numRAM, RAM_PER_CORE) if numRAM else 0)


@router.get(
    "/instancetypes",
    dependencies=[Depends(data_role)],
    description="Returns dictionary of instance types that match requirements. Each instance type has information on performance/pricing ratio and pricing per vcpu.",
    response_description="Dictionary of instance types",
    response_model=InstanceTypesProvision,
)
async def get_instance_types(
    region: Region,
    total_vcpus: int,
    product_description: ProductDescription,
    mem_per_vcpu: int,
    sort_by: ProvisionInstanceOrderCriteria = ProvisionInstanceOrderCriteria.price_performance,
    include_instance_types: Optional[List[str]] = Query(
        None, description="List of instance types to include"
    ),
    excluded_instance_types: Optional[List[str]] = Query(
        None, description="List of instance types to exclude"
    ),
    limit: Optional[int] = Query(
        100, ge=0, description="Limit the number of instance types returned. If 0, return all."
    ),
):
    try:
        storage = AsyncSpotStorage()
        result = await storage.get_instance_types_ratios(
            region, product_description, mem_per_vcpu, limit
        )

        def matches_pattern(list_patterns: Optional[List[str]], occurence: str) -> bool:
            if list_patterns is None:
                return False
            return any(fnmatch(occurence, pattern) for pattern in list_patterns)

        response = {}
        for row in result:
            instance_type = row["instance_type"]

            if (
                include_instance_types is None
                or matches_pattern(include_instance_types, instance_type)
            ) and (
                excluded_instance_types is None
                or not matches_pattern(excluded_instance_types, instance_type)
            ):
                vcpus = min(total_vcpus, row["vcpu"])
                avg_spot_price = row["avg_spot_price"]
                response[instance_type] = {
                    "avg_spot_price": avg_spot_price,
                    "price_per_vcpu": avg_spot_price / vcpus,
                    "performance_ratio": (row["single_core"] * vcpus) / avg_spot_price,
                }

        sort_key = {
            ProvisionInstanceOrderCriteria.price_performance: lambda x: -x[1][
                "performance_ratio"
            ],
            ProvisionInstanceOrderCriteria.total_price: lambda x: x[1][
                "avg_spot_price"
            ],
            ProvisionInstanceOrderCriteria.vcpu_price: lambda x: x[1]["price_per_vcpu"],
        }.get(
            sort_by, lambda x: -x[1]["performance_ratio"]
        )  # Default to price_performance

        instance_types = dict(sorted(response.items(), key=sort_key))
        response = {
            "region": region,
            "timestamp": datetime.now(),
            "instance_types": instance_types,
        }
        return response

    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get(
    "/v2",
    dependencies=[Depends(data_role)],
    description="Returns list of provision plans. Each plan contains the instance type, spot price, on-demand price, and other relevant information.",
    response_description="List of provision plans",
    response_model=List[ProvisionPlan],
)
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
        result = await storage.get_last_spot_price(
            [region], instances, [PRODUCT_DESCRIPTION]
        )
        response = []
        for row in result:
            instance = {}
            instance["Region"] = row["region"]
            instance["AvailabilityZone"] = row["av_zone"]
            instance["InstanceType"] = row["instance_type"]
            instance["ProductDescription"] = row["product_description"]

            instance["RequestedVCpus"] = num_cpus
            instance["RequestedRAM"] = num_ram

            instance["NumRequiredMachines"] = ceil(num_cpus, row["vcpu"])
            instance["SpotPrice"] = round(
                row["spot_price"] * instance["NumRequiredMachines"], 4
            )
            instance["OnDemandPrice"] = (
                round(row["on_demand_price"] * instance["NumRequiredMachines"], 4)
                if row["on_demand_price"]
                else None
            )
            instance["EvictionRisk"] = row["eviction_risk"]
            instance["VCpusPerUnit"] = row["vcpu"]
            instance["RAMPerUnit"] = row["memory"]
            instance["TotalVCpus"] = row["vcpu"] * instance["NumRequiredMachines"]
            instance["TotalRAM"] = row["memory"] * instance["NumRequiredMachines"]

            instance["SpotPricePerUnit"] = row["spot_price"]
            instance["OnDemandPricePerUnit"] = (
                row["on_demand_price"] if row["on_demand_price"] else None
            )
            response.append(instance)

        # sort instances by price
        instances = sorted(
            response,
            key=lambda x: (
                x["EvictionRisk"] if x["EvictionRisk"] is not None else float("inf"),
                x["SpotPrice"],
            ),
        )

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


@router.post(
    "/{type}",
    dependencies=[Depends(provision_post_role)],
    description="Handles requests for events such as evictions, rebalance recommendations, or launches. Token to be used is not the bearer but a specific one",
)
async def handle_request(
    type: EventType,
    data: dict = Body(..., description="Data to be sent to the event handler"),
):
    try:
        accepted_types = ["launch", "rebalance", "eviction"]
        if type not in accepted_types:
            raise HTTPException(status_code=400, detail="Invalid request type")
        print(data)
        key = f"{type}/{str(uuid.uuid4())}.json"
        aws_executor = AWSActionExecutor()
        print("init")
        aws_executor.upload_file(BUCKET_EVENTS, key, json.dumps(data))
        print("uploaded")
        return {"message": f"{type.capitalize()} request sent"}

    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION


@router.get("/v1", dependencies=[Depends(data_role)])
async def build_provision_plan_depricated(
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
        storage = AsyncSpotStorage()
        result = (
            await storage.get_provision_plan(
                region, num_cpus, num_ram, RAM_PER_CORE, PRODUCT_DESCRIPTION
            )
            or {}
        )
        response = []
        for row in result:
            instance = {}
            instance["Region"] = row["region"]
            instance["AvailabilityZone"] = row["av_zone"]
            instance["InstanceType"] = row["instance_type"]
            instance["ProductDescription"] = row["product_description"]

            instance["RequestedVCpus"] = num_cpus
            instance["RequestedRAM"] = num_ram * 1024

            instance["NumRequiredMachines"] = ceil(num_cpus, row["vcpu"])
            instance["SpotPrice"] = round(
                row["spot_price"] * instance["NumRequiredMachines"], 4
            )
            instance["OnDemandPrice"] = (
                round(row["on_demand_price"] * instance["NumRequiredMachines"], 4)
                if row["on_demand_price"]
                else None
            )
            instance["EvictionRisk"] = row["eviction_risk"]
            instance["VCpusPerUnit"] = row["vcpu"]
            instance["RAMPerUnit"] = row["memory"]
            instance["TotalVCpus"] = row["vcpu"] * instance["NumRequiredMachines"]
            instance["TotalRAM"] = row["memory"] * instance["NumRequiredMachines"]

            instance["SpotPricePerUnit"] = row["spot_price"]
            instance["OnDemandPricePerUnit"] = (
                row["on_demand_price"] if row["on_demand_price"] else None
            )
            response.append(instance)

        # sort instances by price
        instances = sorted(
            response,
            key=lambda x: (
                x["EvictionRisk"] if x["EvictionRisk"] is not None else float("inf"),
                x["SpotPrice"],
            ),
        )
        print("sorted")
        return instances

    except AsyncStorageError as e:
        print(e)
        raise DATABASE_EXCEPTION
    except HTTPException as e:
        raise e
    except Exception as e:
        print(e)
        raise INTERNAL_SERVER_EXCEPTION
