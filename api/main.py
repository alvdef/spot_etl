from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

from .routers import get_spot, get_ondemand, task
from .dependencies import data_role
from api import service_start, task_manager
from .auth.endpoints import auth_app

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],
)

app.mount('/auth', auth_app)


app.include_router(task.router)
app.include_router(get_spot.router)
app.include_router(get_ondemand.router)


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