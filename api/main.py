from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from typing import List
from dotenv import load_dotenv
from contextlib import asynccontextmanager
from mangum import Mangum

from database import AsyncpgDatabaseManager

from routers import get_spot, get_ondemand, task, provision
from core.dependencies import data_role
from auth import local_router

service_start = datetime.now()
task_manager = None

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await AsyncpgDatabaseManager.initialize(pool=False)
    yield
    await AsyncpgDatabaseManager.close()


app = FastAPI(
    lifespan=lifespan,
    servers=[
        {"url": "http://localhost:8000", "description": "Local Development"},
        {
            "url": "https://6uu9a5ajj3.execute-api.us-east-1.amazonaws.com/prod",
            "description": "Production",
        },
    ],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],
)


app.include_router(local_router)
app.include_router(task.router)
app.include_router(get_spot.router)
app.include_router(get_ondemand.router)
app.include_router(provision.router)


@app.get("/helloworld")
async def hello_world():
    return {"message": "Hello World"}


@app.get("/status")
async def status(roles: List[str] = Depends(data_role)):
    return {"serviceRunningSince": service_start}


handler = Mangum(app)
