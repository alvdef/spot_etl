from fastapi import FastAPI, Depends, HTTPException

from .routers import get_data, task
from .dependencies import data_role
from api import service_start, task_manager
from .auth.endpoints import auth_app

app = FastAPI()
app.mount('/auth', auth_app)


app.include_router(task.router)
app.include_router(get_data.router)


@app.get("/")
async def hello_world():
    return {"message": "Hello World"}


@app.get("/status")
# @app.get("/status")
async def status(roles: 'list[str]' = Depends(data_role)):
    
    return {
        "serviceRunningSince": service_start,
        "tasksStatus": task_manager.task_status_summary()
    }