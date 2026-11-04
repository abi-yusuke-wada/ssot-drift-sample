from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import ErrorCode


class Task(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int = Field(gt=0)
    title: str = Field(min_length=1)
    completed: bool


class ApiError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: ErrorCode
    message: str
