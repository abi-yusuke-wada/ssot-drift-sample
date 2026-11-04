import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core import env_keys
from app.core.errors import ApiProblem
from app.schemas import ApiError, Task
from app.services.tasks import get_task, list_tasks


def create_app() -> FastAPI:
    # API contract version is independent of deployment configuration so that
    # regenerating OpenAPI is deterministic across application environments.
    application = FastAPI(title="SSOT Drift API", version="1.0.0")
    application.state.app_version = os.getenv(env_keys.APP_VERSION, "0.1.0")
    origins = os.getenv(env_keys.CORS_ORIGINS, "http://localhost:5173")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=[origin.strip() for origin in origins.split(",") if origin.strip()],
        allow_methods=["GET"],
        allow_headers=["*"],
    )

    @application.exception_handler(ApiProblem)
    async def api_problem_handler(_request: Request, error: ApiProblem) -> JSONResponse:
        payload = ApiError(code=error.code, message=error.message)
        return JSONResponse(status_code=error.status_code, content=payload.model_dump(mode="json"))

    @application.get("/api/tasks", response_model=list[Task], operation_id="list_tasks")
    def tasks() -> list[Task]:
        return list_tasks()

    @application.get(
        "/api/tasks/{task_id}",
        response_model=Task,
        responses={400: {"model": ApiError}, 404: {"model": ApiError}},
        operation_id="get_task",
    )
    def task(task_id: str) -> Task:
        return get_task(task_id)

    return application
