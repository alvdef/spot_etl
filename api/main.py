from fastapi import FastAPI
from fastapi.security import OAuth2PasswordBearer

from .routers import get_data, task

app = FastAPI()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

app.include_router(task.router)
app.include_router(get_data.router)


@app.get("/")
async def hello_world():
    return {"message": "Hello World"}
    