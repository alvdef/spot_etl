from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends

from scripts.data_retriever import main as retrieval_main

from ..dependencies import verify_token
from ..utils import handle_dates
from api import task_manager

router = APIRouter(
    prefix="/retrieval",
    tags=["retrieval"],
    # dependencies=[Depends(get_token_header)],
    responses={404: {"description": "Not found"}},
)

@router.get("/start")
async def start_retrieval(
    user_id: str = Depends(verify_token),
    start_time: datetime | None = None, 
    end_time: datetime | None = None,
):
    # invalid format handled there
    start, end = handle_dates(start_time, end_time)    
    try:
        task_manager.submit_task(user_id, retrieval_main, start, end)
        
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))    

    return {"message": "Task started"}


@router.get("/stop")
async def stop_retrieval(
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
async def retrieval_status(
    user_id: str = Depends(verify_token),
):
    try:
        status = task_manager.get_status_one(user_id)
    
    except KeyError as e:
        raise HTTPException(status_code=404, detail=str(e))
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) # finished/could not cancel

    return {"message": status}
