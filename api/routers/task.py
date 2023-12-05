from fastapi import APIRouter, HTTPException, Depends, Request
from packages.data_storage import postgres

from scripts.data_retriever import main as retrieval_main
from scripts.data_control import main as control_main
from scripts.analytics import main as stats_main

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
    start: str | None = None, 
    end: str | None = None,
    
    ondemand: bool | None = False,
    analysis_operation: str | None = None
):
    ip = str(request.client.host)
    # invalid format handled there
    start, end = handle_dates(start, end)
    storage = postgres.PostgresClient(logger)
    task_id = storage.new_task(user_id, task, ip)
    try:
        if task == "retrieval":
            task_manager.submit_task(task_id, retrieval_main, task_id, start, end, ondemand)
        elif task == "control":
            task_manager.submit_task(task_id, control_main, start, end, ondemand)
        elif task == "analytics":
            if analysis_operation is None:
                raise HTTPException(status_code=400, detail="No analysis operation provided")
            else:
                task_manager.submit_task(task_id,  stats_main, analysis_operation, start, end)
       
        else:
            raise HTTPException(status_code=400, detail=f"Invalid task: {task}")
        
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"message": "Task started", "task_id": task_id}


@router.get("/stop")
async def stop_task(
    task_id: str,
):
    if task_id is None:
        raise HTTPException(status_code=400, detail="No task id provided")
    
    try:
        msg = task_manager.cancel_task(task_id)
            
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) # no task running
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) # finished/could not cancel
    
    return {"message": msg}
        
        
@router.get("/status")
async def status_task(
    task_id: str,
):
    if task_id is None:
        raise HTTPException(status_code=400, detail="No task id provided")
    
    try:
        status = task_manager.get_status_one(task_id)
    
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) # finished/could not cancel

    return {"message": status}
