from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Request

from packages.database.asyncr.app_storage import AsyncAppStorage
from scripts.data_retriever import main as retrieval_main
from scripts.data_control import main as control_main

# from scripts.analytics import main as stats_main

from api import task_manager, logger
from api.utils import handle_dates
from api.dependencies import get_user_id, task_role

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
    ondemand: Optional[bool] = False,
    analysis_operation: Optional[str] = None,
):
    ip = str(request.client.host) if request.client is not None else "Unknown"
    # invalid format handled there
    start_time, end_time = handle_dates(start, end)
    storage = AsyncAppStorage(logger)
    task_id = await storage.new_task(user_id, task, ip)
    if task_id is None:
        raise HTTPException(status_code=500, detail="Could not create task")

    try:
        if task == "retrieval":
            task_manager.submit_task(
                task_id,
                user_id,
                retrieval_main,
                task_id,
                start_time,
                end_time,
                ondemand,
            )
        elif task == "control":
            task_manager.submit_task(
                task_id, user_id, control_main, start_time, end_time, ondemand
            )
        elif task == "analytics":
            if analysis_operation is None:
                raise HTTPException(
                    status_code=400, detail="No analysis operation provided"
                )

            # task_manager.submit_task(task_id, user_id, stats_main, analysis_operation, start_time, end_time)
        else:
            raise HTTPException(status_code=400, detail=f"Invalid task: {task}")

    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"message": "Task started", "task_id": task_id}


@router.get("/cancel")
async def cancel_task(
    task_id: str,
    user_id: str = Depends(get_user_id),
):
    if task_id is None:
        raise HTTPException(status_code=400, detail="No task id provided")

    try:
        storage = AsyncAppStorage(logger)

        msg = task_manager.cancel_task(task_id, user_id)
        status = await storage.update_task_status(user_id, task_id, "cancelled")

    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))  # no task running

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))  # finished/could not cancel

    return {"message": msg, "status": status}


@router.get("/status")
async def status_task(
    task_id: str,
    user_id: str = Depends(get_user_id),
):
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
