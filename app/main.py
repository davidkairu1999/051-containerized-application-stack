import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi import Path as ApiPath
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.store import Store


class TaskInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def nonblank(cls, title):
        if not title.strip():
            raise ValueError("title must contain visible text")
        return title.strip()


class TaskUpdate(TaskInput):
    done: bool


def create_app(store=None, attempts=20, retry_delay=0.5):
    database = store if store is not None else Store()

    @asynccontextmanager
    async def lifespan(_app):
        for attempt in range(attempts):
            try:
                database.initialize()
                break
            except psycopg.OperationalError:
                if attempt == attempts - 1:
                    raise RuntimeError("database unavailable during bounded startup") from None
                time.sleep(retry_delay)
        yield

    application = FastAPI(title="Project 051 · Task Stack", lifespan=lifespan)

    @application.exception_handler(psycopg.Error)
    async def database_error(_request, _error):
        return JSONResponse(status_code=503, content={"detail": "database temporarily unavailable"})

    @application.get("/", include_in_schema=False)
    def home():
        return FileResponse(Path(__file__).with_name("index.html"))

    @application.get("/health")
    def health():
        return {"status": "alive"}

    @application.get("/ready")
    def ready():
        database.ready()
        return {"status": "ready", "storage": "postgresql"}

    @application.get("/api/tasks")
    def tasks():
        return database.list()

    @application.post("/api/tasks", status_code=201)
    def create(task: TaskInput):
        return database.create(task.title)

    @application.put("/api/tasks/{task_id}")
    def update(task_id: Annotated[int, ApiPath(ge=1, le=2147483647)], task: TaskUpdate):
        result = database.update(task_id, task.title, task.done)
        if result is None:
            raise HTTPException(404, "task not found")
        return result

    @application.delete("/api/tasks/{task_id}", status_code=204)
    def delete(task_id: Annotated[int, ApiPath(ge=1, le=2147483647)]):
        if database.delete(task_id) is None:
            raise HTTPException(404, "task not found")

    return application


app = create_app()
