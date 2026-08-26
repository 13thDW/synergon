"""Task routing — match tasks to machines by capabilities and tags."""

from __future__ import annotations

from synergon.config import FederationConfig, MachineSpec


def pick_machine(
    config: FederationConfig,
    *,
    tag: str | None = None,
    role: str | None = None,
    min_ram_gb: float | None = None,
    gpu: bool = False,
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

    candidates.sort(key=lambda m: m.capabilities.get("ram_gb", 0), reverse=True)
    return candidates[0]


def pick_machine_for_task(config: FederationConfig, task_type: str) -> MachineSpec | None:
    routing_rules: dict[str, dict] = {
        "coding": {"gpu": True, "min_ram_gb": 16},
        "inference": {"gpu": True, "min_ram_gb": 16},
        "research": {},
        "monitoring": {"role": "server"},
        "backup": {"role": "server"},
        "voice": {"role": "voice"},
    }
    rule = routing_rules.get(task_type, {})
    machine = pick_machine(config, **rule)
    if machine is None:
        machine = pick_machine(config)
    return machine
