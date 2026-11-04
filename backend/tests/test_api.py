import asyncio

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response

from app.core import env_keys
from app.core.errors import ErrorCode
from app.main import create_app


def request(
    application: FastAPI, method: str, path: str, headers: dict[str, str] | None = None
) -> Response:
    async def perform_request() -> Response:
        async with AsyncClient(
            transport=ASGITransport(app=application), base_url="http://test"
        ) as client:
            return await client.request(method, path, headers=headers)

    return asyncio.run(perform_request())


def test_api_serializes_tasks_and_exposes_one_task() -> None:
    application = create_app()
    catalog = request(application, "GET", "/api/tasks")
    detail = request(application, "GET", "/api/tasks/2")
    assert catalog.status_code == 200
    assert [item["id"] for item in catalog.json()] == [1, 2]
    assert detail.status_code == 200
    assert detail.json() == {
        "id": 2,
        "title": "Check copies for drift",
        "completed": False,
    }


def test_api_uses_one_error_shape_for_invalid_and_missing_identifiers() -> None:
    application = create_app()
    invalid = request(application, "GET", "/api/tasks/not-a-number")
    nonpositive = request(application, "GET", "/api/tasks/0")
    missing = request(application, "GET", "/api/tasks/999")
    assert invalid.status_code == 400
    assert nonpositive.status_code == 400
    assert (
        invalid.json()
        == nonpositive.json()
        == {
            "code": ErrorCode.INVALID_TASK_ID.value,
            "message": "Task ID must be a positive integer.",
        }
    )
    assert missing.status_code == 404
    assert missing.json() == {
        "code": ErrorCode.TASK_NOT_FOUND.value,
        "message": "Task not found.",
    }


def test_factory_reads_deployment_environment_without_changing_openapi(monkeypatch) -> None:
    monkeypatch.setenv(env_keys.APP_VERSION, "deployment-one")
    first = create_app()
    monkeypatch.setenv(env_keys.APP_VERSION, "deployment-two")
    second = create_app()
    assert first.state.app_version == "deployment-one"
    assert second.state.app_version == "deployment-two"
    assert first.openapi() == second.openapi()


def test_cors_uses_configured_origins_and_rejects_others(monkeypatch) -> None:
    monkeypatch.setenv(env_keys.CORS_ORIGINS, "https://one.example, https://two.example")
    application = create_app()
    allowed = request(
        application,
        "OPTIONS",
        "/api/tasks",
        headers={
            "Origin": "https://two.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    rejected = request(
        application,
        "OPTIONS",
        "/api/tasks",
        headers={
            "Origin": "https://unknown.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "https://two.example"
    assert rejected.status_code == 400
    assert "access-control-allow-origin" not in rejected.headers


def test_openapi_defines_tasks_and_error_contracts() -> None:
    schema = create_app().openapi()
    schemas = schema["components"]["schemas"]
    assert schemas["ErrorCode"]["enum"] == [code.value for code in ErrorCode]
    assert set(schemas["Task"]["required"]) == {"id", "title", "completed"}
    assert set(schemas["ApiError"]["required"]) == {"code", "message"}
    operation = schema["paths"]["/api/tasks/{task_id}"]["get"]
    for status in ("400", "404"):
        response = operation["responses"][status]["content"]["application/json"]["schema"]
        assert response["$ref"] == "#/components/schemas/ApiError"
