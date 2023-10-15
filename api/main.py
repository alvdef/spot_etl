from fastapi import FastAPI

from .routers import retrieval

app = FastAPI()
app.include_router(retrieval.router)


@app.get("/")
async def hello_world():
    return {"message": "Hello World"}
    