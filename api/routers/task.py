from fastapi import APIRouter, HTTPException, Depends

from scripts.data_retriever import main as retrieval_main
from scripts.data_control import main as control_main
from scripts.analytics import main as stats_main

from ..dependencies import verify_token
from ..utils import handle_dates
from api import task_manager

router = APIRouter(
    prefix="/task",
    tags=["retrieval, control, analytics"],
    # dependencies=[Depends(get_token_header)],
    responses={404: {"description": "Not found."}},
)

@router.get("/start/{task}")
async def start_task(
    task: str,
    user_id: str = Depends(verify_token),
    start: str | None = None, 
    end: str | None = None,
    
    ondemand: bool | None = False,
    analysis_operation: str | None = None
):
    # invalid format handled there
    start, end = handle_dates(start, end)   
    task_id = get_task_id(user_id, task)
    try:
        if task == "retrieval":
            task_manager.submit_task(task_id, user_id, retrieval_main, start, end, ondemand)
        elif task == "control":
            task_manager.submit_task(task_id, user_id, control_main, start, end, ondemand)
        elif task == "analytics":
            if analysis_operation is None:
                raise HTTPException(status_code=400, detail="No analysis operation provided")
            else:
                task_manager.submit_task(task_id, user_id, stats_main, analysis_operation, start, end)
       
        else:
            raise HTTPException(status_code=400, detail=f"Invalid task: {task}")
        
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"message": "Task started"}


@router.get("/stop")
async def stop_task(
    user_id: str = Depends(verify_token),
):
    try:
        msg = task_manager.cancel_task(user_id)
            
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e)) # no task running
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) # finished/could not cancel
    
    return {"message": msg}
        
        
@router.get("/status")
async def status_task(
    user_id: str = Depends(verify_token),
):
    try:
        status = task_manager.get_status_one(user_id)
    
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) # finished/could not cancel

    return {"message": status}
