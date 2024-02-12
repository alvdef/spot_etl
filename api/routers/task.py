from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Request

from database import AsyncAppStorage
from log import get_logger

from core.utils import handle_dates
from core.dependencies import get_user_id, task_role
from api_tasks import LambdaTaskManager

logger = get_logger()
router = APIRouter(
    prefix="/task",
    tags=["retrieval, control, analytics"],
    dependencies=[Depends(task_role)],
    responses={404: {"description": "Not found."}},
)


@router.get("/start/{task}")
async def start_task(
    request: Request,
    task: str,
    user_id: str = Depends(get_user_id),
    start: Optional[str] = None,
    end: Optional[str] = None,
    on_demand: Optional[bool] = False,
):
    ip = str(request.client.host) if request.client is not None else "Unknown"
    start_time, end_time = handle_dates(start, end)

    try:
        task_manager = LambdaTaskManager(logger=logger)
        func_id = task_manager.submit_task(
            "retrieval", start_time, end_time, on_demand
        )

        storage = AsyncAppStorage(logger)
        task_id = await storage.new_task(user_id, task, ip, func_id)

    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"message": "Task started", "task_id": task_id}


@router.get("/status")
async def status_task(task_id: str, user_id: str = Depends(get_user_id)):
    if task_id is None:
        raise HTTPException(status_code=400, detail="No task id provided")

    try:
        storage = AsyncAppStorage(logger)
        status = await storage.get_task_status(user_id, task_id)

    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))  # finished/could not cancel

    if status is None:
        raise HTTPException(status_code=404, detail="No task found")

    return {
        "task_id": status[0],
        "user_id": status[1],
        "task_type": status[2],
        "ip": status[3],
        "exec_start": status[4],
        "exec_end": status[5],
        "task_status": status[6],
    }
