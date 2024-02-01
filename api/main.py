from typing import List
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from mangum import Mangum

from packages.database import AsyncpgDatabaseManager

from api.routers import get_spot, get_ondemand, task, get_aws
from api.dependencies import data_role
from api import service_start
from api.auth.endpoints import auth_app


@asynccontextmanager
async def lifespan(app: FastAPI):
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
    return {
        "serviceRunningSince": service_start,
    }
