"""SSH execution backend."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import asyncssh

from synergon.config import MachineSpec


@dataclass
class ExecResult:
    machine: str
    command: str
    stdout: str
    stderr: str
    exit_code: int

    @property
    def ok(self) -> bool:
        return self.exit_code == 0

    @property
    def output(self) -> str:
        return self.stdout.strip() if self.ok else self.stderr.strip()


async def run_on_machine(machine: MachineSpec, command: str, timeout: float = 30.0) -> ExecResult:
    connect_opts: dict = {
        "host": machine.host,
        "port": machine.port,
        "username": machine.user,
        "known_hosts": None,
    }
    if machine.ssh_key:
        connect_opts["client_keys"] = [machine.ssh_key]

    async with asyncssh.connect(**connect_opts) as conn:
        result = await asyncio.wait_for(conn.run(command), timeout=timeout)
        return ExecResult(
            machine=machine.name,
            command=command,
            stdout=result.stdout or "",
            stderr=result.stderr or "",
            exit_code=result.exit_status or 0,
        )


async def probe_machine(machine: MachineSpec) -> dict | None:
    probe_script = (
        "python3 -c \""
        "import json, os, platform, shutil; "
        "d = {"
        "'os': platform.system().lower(), "
        "'arch': platform.machine(), "
        "'cpu_count': os.cpu_count(), "
        "'ram_gb': round(os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 1024**3, 1), "
        "'hostname': platform.node(), "
        "'python': platform.python_version(), "
        "'disk_free_gb': round(shutil.disk_usage('/').free / 1024**3, 1)"
        "}; "
        "print(json.dumps(d))"
        "\""
    )
    try:
        result = await run_on_machine(machine, probe_script, timeout=10.0)
        if result.ok:
            import json
            return json.loads(result.stdout.strip())
    except Exception:
        pass
    return None


def run_sync(machine: MachineSpec, command: str, timeout: float = 30.0) -> ExecResult:
    return asyncio.run(run_on_machine(machine, command, timeout))


def probe_sync(machine: MachineSpec) -> dict | None:
    return asyncio.run(probe_machine(machine))
