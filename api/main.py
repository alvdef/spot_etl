from fastapi import FastAPI

from .routers import retrieval, control

app = FastAPI()
app.include_router(retrieval.router)
app.include_router(control.router)


@app.get("/")
async def hello_world():
    return {"message": "Hello World"}
    