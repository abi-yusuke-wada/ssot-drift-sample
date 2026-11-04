from app.core.errors import ApiProblem, ErrorCode
from app.schemas import Task

_TASKS = (
    Task(id=1, title="Choose a source of truth", completed=True),
    Task(id=2, title="Check copies for drift", completed=False),
)


def list_tasks() -> list[Task]:
    return list(_TASKS)


def get_task(task_id: str) -> Task:
    if not task_id.isdecimal() or int(task_id) < 1:
        raise ApiProblem(
            400,
            ErrorCode.INVALID_TASK_ID,
            "Task ID must be a positive integer.",
        )

    identifier = int(task_id)
    for task in _TASKS:
        if task.id == identifier:
            return task

    raise ApiProblem(404, ErrorCode.TASK_NOT_FOUND, "Task not found.")
