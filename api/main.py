from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from typing import List
from dotenv import load_dotenv
from contextlib import asynccontextmanager
from mangum import Mangum

from database import AsyncpgDatabaseManager
from api_tasks import LambdaTaskManager
from log import get_logger

from routers import get_spot, get_ondemand, task, get_aws
from core.dependencies import data_role
from auth.endpoints import auth_app

service_start = None
task_manager = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger = get_logger()
    task_manager = LambdaTaskManager(logger)
    service_start = datetime.utcnow()
    load_dotenv()
    await AsyncpgDatabaseManager.initialize()
    yield
    await AsyncpgDatabaseManager.close()


app = FastAPI(lifespan=lifespan)
handler = Mangum(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],
)

app.mount("/auth", auth_app)


app.include_router(task.router)
app.include_router(get_spot.router)
app.include_router(get_ondemand.router)
app.include_router(get_aws.router)


@app.get("/")
async def hello_world():
    return {"message": "Hello World"}


@app.get("/status")
async def status(roles: List[str] = Depends(data_role)):
    return {"serviceRunningSince": service_start}  # noqa: defined in lifespan
