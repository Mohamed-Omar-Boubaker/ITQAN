"""Hardware detection used by capability resolution (never guessed)."""
from __future__ import annotations

import os
import shutil
import subprocess

import psutil
from pydantic import BaseModel


class GpuInfo(BaseModel):
    name: str
    vendor: str = "nvidia"
    memory_total_mb: int | None = None
    memory_free_mb: int | None = None
    driver_version: str | None = None


class HardwareInfo(BaseModel):
    cpu_logical: int
    cpu_physical: int | None
    ram_total_bytes: int
    ram_available_bytes: int
    gpus: list[GpuInfo] = []

    @property
    def cuda_available(self) -> bool:
        return any(g.vendor == "nvidia" for g in self.gpus)


def _nvidia_gpus() -> list[GpuInfo]:
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    try:
        out = subprocess.run(
            [exe, "--query-gpu=name,memory.total,memory.free,driver_version", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=8, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if out.returncode != 0:
        return []
    gpus = []
    for line in out.stdout.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 4:
            def _int(s: str) -> int | None:
                return int(s) if s.isdigit() else None
            gpus.append(GpuInfo(name=parts[0], memory_total_mb=_int(parts[1]), memory_free_mb=_int(parts[2]),
                                driver_version=parts[3]))
    return gpus


def detect_hardware() -> HardwareInfo:
    vm = psutil.virtual_memory()
    return HardwareInfo(
        cpu_logical=os.cpu_count() or 1,
        cpu_physical=psutil.cpu_count(logical=False),
        ram_total_bytes=vm.total,
        ram_available_bytes=vm.available,
        gpus=_nvidia_gpus(),
    )
