"""Consent-driven, isolated installation of optional local quantization tools."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .settings import Settings


class OptionalToolSetup:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = settings.data_dir / "tools"
        self.env = self.root / "gptqmodel-env"
        self.python = self.env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.state_path = self.root / "gptqmodel-setup.json"
        self._lock = threading.Lock()
        self._start_lock = threading.Lock()
        self._worker: threading.Thread | None = None

    def _load(self) -> dict[str, Any]:
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, **updates: Any) -> dict[str, Any]:
        with self._lock:
            state = self._load()
            state.update(updates)
            state["updated_at"] = datetime.now(UTC).isoformat()
            self.root.mkdir(parents=True, exist_ok=True)
            temp = self.state_path.with_suffix(".tmp")
            temp.write_text(json.dumps(state, indent=2), encoding="utf-8")
            os.replace(temp, self.state_path)
            return state

    def status(self) -> dict[str, Any]:
        state = self._load()
        if state.get("phase") == "installing" and (self._worker is None or not self._worker.is_alive()):
            state = self._save(phase="failed", progress=0,
                               message="Tool setup was interrupted when ITQAN stopped. Retry setup to continue.",
                               error="The previous setup process did not finish.")
        if self.python.is_file() and state.get("phase") != "installing":
            try:
                check = subprocess.run([str(self.python), "-c", "import importlib.metadata as m, torch; print(m.version('gptqmodel'))"],
                                       capture_output=True, text=True, timeout=10, check=False)
                if check.returncode == 0:
                    state.update({"installed": True, "phase": "ready", "version": check.stdout.strip(), "error": None})
                    self._save(**state)
            except (OSError, subprocess.SubprocessError):
                pass
        return {"id": "gptqmodel", "name": "GPTQModel CPU quantization", "supports_cpu": True,
                "supports": ["GPTQ", "AWQ"], "python": str(self.python), "installed": bool(state.get("installed")),
                "phase": state.get("phase", "not-installed"), "progress": state.get("progress", 0),
                "message": state.get("message", "Install the isolated CPU runtime when you want to run GPTQ or AWQ."),
                "version": state.get("version"), "error": state.get("error"), "log": state.get("log", [])[-20:]}

    def start(self) -> dict[str, Any]:
        with self._start_lock:
            current = self.status()
            if current["phase"] == "installing" or current["installed"]:
                return current
            self._save(installed=False, phase="installing", progress=1, message="Preparing an isolated CPU quantization environment…", error=None, log=[])
            self._worker = threading.Thread(target=self._install, name="itqan-gptqmodel-setup", daemon=True)
            self._worker.start()
            return self.status()

    def _install(self) -> None:
        commands: list[tuple[str, list[str]]] = []
        try:
            if not self.python.is_file():
                commands.append(("Creating isolated Python environment", [sys.executable, "-m", "venv", str(self.env)]))
            commands.extend([
                ("Installing CPU-only PyTorch", [str(self.python), "-m", "pip", "install", "--disable-pip-version-check",
                    "--index-url", "https://download.pytorch.org/whl/cpu", "torch>=2.15"]),
                ("Installing GPTQModel and its dependencies", [str(self.python), "-m", "pip", "install", "--disable-pip-version-check", "gptqmodel"]),
                ("Checking the installed environment", [str(self.python), "-m", "pip", "check"]),
                ("Confirming CPU runtime", [str(self.python), "-c", "import torch, gptqmodel; print('GPTQModel', gptqmodel.__version__, '| PyTorch', torch.__version__, '| CUDA visible', torch.cuda.is_available())"]),
            ])
            total = len(commands)
            logs: list[str] = []
            for index, (label, command) in enumerate(commands):
                self._save(phase="installing", progress=int(index * 90 / total) + 5, message=label, log=logs[-20:])
                proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                                        cwd=str(self.root), env={**os.environ, "PIP_DISABLE_PIP_VERSION_CHECK": "1"})
                out: queue.Queue[str | None] = queue.Queue()
                def reader() -> None:
                    try:
                        assert proc.stdout is not None
                        for line in proc.stdout: out.put(line.rstrip())
                    finally: out.put(None)
                threading.Thread(target=reader, daemon=True).start()
                finished = False
                while proc.poll() is None or not finished:
                    try: line = out.get(timeout=0.3)
                    except queue.Empty: continue
                    if line is None:
                        finished = True
                    elif line:
                        logs.append(line[-1000:]); logs = logs[-50:]
                        if len(logs) % 4 == 0: self._save(log=logs[-20:])
                code = proc.wait()
                if code != 0:
                    detail = next((x for x in reversed(logs) if "error" in x.lower() or "failed" in x.lower()), f"Installer exited with code {code}.")
                    raise RuntimeError(f"{label} failed: {detail}")
            result = subprocess.run([str(self.python), "-c", "import importlib.metadata as m; print(m.version('gptqmodel'))"],
                                    capture_output=True, text=True, timeout=20, check=True)
            version = result.stdout.strip()
            self._save(installed=True, phase="ready", progress=100, message=f"CPU runtime ready · GPTQModel {version}", version=version, error=None, log=logs[-20:])
        except Exception as exc:
            self._save(installed=False, phase="failed", progress=0, message="Setup did not finish. Review the setup log and retry.", error=str(exc))


def setup_from_request(request) -> OptionalToolSetup:
    tool = getattr(request.app.state, "optional_tool_setup", None)
    if tool is None:
        tool = OptionalToolSetup(request.app.state.settings)
        request.app.state.optional_tool_setup = tool
    return tool
