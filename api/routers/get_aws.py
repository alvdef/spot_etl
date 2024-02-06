from fastapi import APIRouter, Depends

from data_collection import AWSInfoRetriever
from log import get_logger

from core.dependencies import data_role
from core.exceptions import INTERNAL_SERVER_EXCEPTION

logger = get_logger()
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
