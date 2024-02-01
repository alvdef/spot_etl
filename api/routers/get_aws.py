from fastapi import APIRouter, Depends
from api.exceptions import INTERNAL_SERVER_EXCEPTION

from packages.data_collection import AWSInfoRetriever

from api import logger
from api.dependencies import data_role

router = APIRouter(
    prefix="/aws",
    tags=["aws"],
    dependencies=[Depends(data_role)],
    responses={404: {"description": "Not found"}},
)


@router.get("/instances")
async def instance_types_from_props(cpu: int, mem_cpu: int):
    try:
        aws_info = AWSInfoRetriever()
        instance_types = await aws_info.infer_instance_types(
            mem_per_cpu=mem_cpu, vcpu=cpu
        )
        return instance_types
    except Exception as e:
        logger.error(e)
        raise INTERNAL_SERVER_EXCEPTION
