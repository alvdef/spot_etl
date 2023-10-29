from fastapi import FastAPI

from .routers import retrieval, control, get_data

app = FastAPI()
app.include_router(retrieval.router)
app.include_router(control.router)
app.include_router(get_data.router)


@app.get("/")
async def hello_world():
    return {"message": "Hello World"}
    