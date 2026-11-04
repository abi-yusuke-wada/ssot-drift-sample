import pytest

from app.core.errors import ApiProblem, ErrorCode
from app.schemas import Task
from app.services.tasks import get_task, list_tasks


def test_lists_a_stable_catalog_without_sharing_the_list() -> None:
    tasks = list_tasks()
    assert tasks == [
        Task(id=1, title="Choose a source of truth", completed=True),
        Task(id=2, title="Check copies for drift", completed=False),
    ]
    tasks.clear()
    assert len(list_tasks()) == 2


@pytest.mark.parametrize(
    ("identifier", "expected"),
    [
        ("1", Task(id=1, title="Choose a source of truth", completed=True)),
        ("2", Task(id=2, title="Check copies for drift", completed=False)),
        ("01", Task(id=1, title="Choose a source of truth", completed=True)),
    ],
)
def test_finds_requested_task(identifier: str, expected: Task) -> None:
    assert get_task(identifier) == expected


@pytest.mark.parametrize("identifier", ["", "0", "-1", "abc", "1.5", " 1", "+1"])
def test_rejects_invalid_identifiers(identifier: str) -> None:
    with pytest.raises(ApiProblem) as caught:
        get_task(identifier)
    assert caught.value.status_code == 400
    assert caught.value.code is ErrorCode.INVALID_TASK_ID
    assert caught.value.message == "Task ID must be a positive integer."


@pytest.mark.parametrize("identifier", ["3", "999"])
def test_distinguishes_missing_tasks_from_invalid_identifiers(identifier: str) -> None:
    with pytest.raises(ApiProblem) as caught:
        get_task(identifier)
    assert caught.value.status_code == 404
    assert caught.value.code is ErrorCode.TASK_NOT_FOUND
    assert caught.value.message == "Task not found."
