"""Task routing — match tasks to machines by capabilities and tags."""

from __future__ import annotations

from synergon.config import FederationConfig, MachineSpec


def score_machine(machine: MachineSpec, *, prefer_gpu: bool = False, prefer_os: str = "") -> float:
    caps = machine.capabilities
    ram = caps.get("ram_gb", 0)
    cpu = caps.get("cpu_count", 1)
    disk = caps.get("disk_free_gb", 0)

    s = ram * 2.0 + cpu * 0.5 + min(disk, 100) * 0.1

    if prefer_gpu and caps.get("gpu", "none") != "none":
        s += 20.0

    if prefer_os and caps.get("os", "") == prefer_os:
        s += 5.0

    return s


def pick_machine(
    config: FederationConfig,
    *,
    tag: str | None = None,
    role: str | None = None,
    min_ram_gb: float | None = None,
    gpu: bool = False,
    prefer_os: str = "",
    exclude: list[str] | None = None,
) -> MachineSpec | None:
    excluded = set(exclude or [])
    candidates: list[MachineSpec] = []

    for m in config.machines:
        if m.name in excluded:
            continue
        if tag and tag not in m.tags:
            continue
        if role and m.role != role:
            continue

        caps = m.capabilities
        if min_ram_gb and caps.get("ram_gb", 0) < min_ram_gb:
            continue
        if gpu and caps.get("gpu", "none") == "none":
            continue

        candidates.append(m)

    if not candidates:
        return None

    candidates.sort(key=lambda m: score_machine(m, prefer_gpu=gpu, prefer_os=prefer_os), reverse=True)
    return candidates[0]


ROUTING_RULES: dict[str, dict] = {
    "coding": {"gpu": True, "min_ram_gb": 16},
    "inference": {"gpu": True, "min_ram_gb": 16},
    "research": {},
    "monitoring": {"role": "server"},
    "backup": {"role": "server"},
    "voice": {"role": "voice"},
    "deploy": {"role": "server", "prefer_os": "linux"},
    "build": {"min_ram_gb": 8},
    "download": {"role": "server"},
}


def pick_machine_for_task(config: FederationConfig, task_type: str) -> MachineSpec | None:
    rule = ROUTING_RULES.get(task_type, {})
    machine = pick_machine(config, **rule)
    if machine is None:
        machine = pick_machine(config)
    return machine
