"""Machine and federation configuration."""

from __future__ import annotations

import os
import platform
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


CONFIG_DIR = Path(os.environ.get("SYNERGON_CONFIG_DIR", "~/.config/synergon")).expanduser()
CONFIG_FILE = CONFIG_DIR / "config.yaml"
MACHINES_FILE = CONFIG_DIR / "machines.yaml"


@dataclass
class MachineSpec:
    name: str
    host: str
    user: str
    port: int = 22
    ssh_key: str | None = None
    role: str = ""
    tags: list[str] = field(default_factory=list)
    capabilities: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict) -> MachineSpec:
        return cls(
            name=data["name"],
            host=data["host"],
            user=data.get("user", "ghost"),
            port=data.get("port", 22),
            ssh_key=data.get("ssh_key"),
            role=data.get("role", ""),
            tags=data.get("tags", []),
            capabilities=data.get("capabilities", {}),
        )

    def to_dict(self) -> dict:
        d: dict[str, Any] = {
            "name": self.name,
            "host": self.host,
            "user": self.user,
        }
        if self.port != 22:
            d["port"] = self.port
        if self.ssh_key:
            d["ssh_key"] = self.ssh_key
        if self.role:
            d["role"] = self.role
        if self.tags:
            d["tags"] = self.tags
        if self.capabilities:
            d["capabilities"] = self.capabilities
        return d


@dataclass
class FederationConfig:
    name: str = "default"
    machines: list[MachineSpec] = field(default_factory=list)

    @classmethod
    def load(cls) -> FederationConfig:
        cfg = cls()
        if MACHINES_FILE.exists():
            data = yaml.safe_load(MACHINES_FILE.read_text()) or {}
            cfg.name = data.get("federation", "default")
            for m in data.get("machines", []):
                cfg.machines.append(MachineSpec.from_dict(m))
        return cfg

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "federation": self.name,
            "machines": [m.to_dict() for m in self.machines],
        }
        MACHINES_FILE.write_text(yaml.dump(data, default_flow_style=False, allow_unicode=True))

    def get_machine(self, name: str) -> MachineSpec | None:
        for m in self.machines:
            if m.name == name:
                return m
        return None


def get_local_capabilities() -> dict[str, Any]:
    mem_bytes = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    mem_gb = round(mem_bytes / (1024**3), 1)

    gpu = "none"
    if platform.system() == "Darwin" and platform.machine() == "arm64":
        gpu = "apple-metal"

    return {
        "os": platform.system().lower(),
        "arch": platform.machine(),
        "cpu_count": os.cpu_count() or 1,
        "ram_gb": mem_gb,
        "gpu": gpu,
        "hostname": platform.node(),
        "python": platform.python_version(),
        "disk_free_gb": round(shutil.disk_usage("/").free / (1024**3), 1),
    }
