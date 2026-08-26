"""Execute tasks on remote machines via SSH."""

from __future__ import annotations

from synergon.config import FederationConfig
from synergon.router import pick_machine, pick_machine_for_task
from synergon.ssh import run_sync, ExecResult
from synergon.tasks import TaskStore, TaskStatus


def execute_task(
    config: FederationConfig,
    store: TaskStore,
    command: str,
    *,
    target: str | None = None,
    task_type: str = "",
    timeout: float = 30.0,
) -> ExecResult:
    if target:
        machine = config.get_machine(target)
        if machine is None:
            raise ValueError(f"Unknown machine: {target}")
    else:
        if task_type:
            machine = pick_machine_for_task(config, task_type)
        else:
            machine = pick_machine(config)
        if machine is None:
            raise ValueError("No machines configured")

    task = store.create(command=command, target=machine.name, task_type=task_type)
    store.update_status(task.id, TaskStatus.RUNNING)

    try:
        result = run_sync(machine, command, timeout=timeout)
        status = TaskStatus.DONE if result.ok else TaskStatus.FAILED
        store.update_status(
            task.id,
            status,
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
        )
        return result
    except Exception as exc:
        store.update_status(
            task.id,
            TaskStatus.FAILED,
            stderr=str(exc),
            exit_code=-1,
        )
        raise
