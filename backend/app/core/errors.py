"""The only source of API error codes."""

from enum import StrEnum


class ErrorCode(StrEnum):
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    INVALID_TASK_ID = "INVALID_TASK_ID"


class ApiProblem(Exception):
    def __init__(self, status_code: int, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
