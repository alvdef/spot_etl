from fastapi import FastAPI, Depends
from fastapi.security import OAuth2PasswordBearer

from .routers import get_data, task
from .dependencies import verify_token
from api import service_start, task_manager

app = FastAPI()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app.include_router(task.router)
app.include_router(get_data.router)

>
@app.get("/")
async def hello_world():
    return {"message": "Hello World"}


@app.get("/status", dependencies=[Depends(verify_token)])
async def status():
    return {
        "ServiceRunningSince": service_start,
        "TasksStatus": task_manager.task_status_summary()
    }