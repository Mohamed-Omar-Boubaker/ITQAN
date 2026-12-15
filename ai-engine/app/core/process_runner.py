"""Safe subprocess execution: argument lists only (never a shell), streaming output, timeout,
cancellation, process-tree termination, optional lower priority, and real peak-RSS sampling."""
from __future__ import annotations

import logging
import os
import subprocess
import sys
import threading
import time
from collections import deque
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import psutil

from .errors import EngineError

log = logging.getLogger(__name__)


@dataclass
class ProcessResult:
    returncode: int | None
    duration_s: float
    timed_out: bool = False
    cancelled: bool = False
    peak_rss_bytes: int | None = None
    tail: list[str] = field(default_factory=list)


def _kill_tree(pid: int) -> None:
    try:
        parent = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return
    procs = parent.children(recursive=True) + [parent]
    for p in procs:
        try:
            p.terminate()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(procs, timeout=5)
    for p in alive:
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass


def validate_args(args: Sequence[str]) -> list[str]:
    if isinstance(args, (str, bytes)) or not args:
        raise EngineError("INVALID_COMMAND", "Command must be a non-empty list of arguments.", status=500)
    out = []
    for a in args:
        if not isinstance(a, str) or "\x00" in a:
            raise EngineError("INVALID_COMMAND", "Command arguments must be strings without NUL bytes.", status=500)
        out.append(a)
    exe = Path(out[0])
    if not exe.is_absolute() or not exe.is_file():
        raise EngineError("INVALID_EXECUTABLE", "Executable must be an absolute path to an existing file.",
                          details={"executable": out[0]}, status=500)
    return out


def run_process(
    args: Sequence[str],
    *,
    timeout_s: float,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
    on_line: Callable[[str], None] | None = None,
    cancel_event: threading.Event | None = None,
    low_priority: bool = False,
    tail_lines: int = 200,
) -> ProcessResult:
    argv = validate_args(args)
    creationflags = 0
    if sys.platform == "win32":
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
    start = time.monotonic()
    proc = subprocess.Popen(
        argv, cwd=str(cwd) if cwd else None, env=env, shell=False,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace", bufsize=1, creationflags=creationflags,
    )
    if low_priority:
        try:
            psutil.Process(proc.pid).nice(
                psutil.BELOW_NORMAL_PRIORITY_CLASS if sys.platform == "win32" else 10)
        except (psutil.Error, OSError):
            pass

    tail: deque[str] = deque(maxlen=tail_lines)
    peak = {"rss": 0}
    stop_monitor = threading.Event()

    def reader() -> None:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.rstrip("\r\n")
            tail.append(line)
            if on_line:
                try:
                    on_line(line)
                except Exception:  # noqa: BLE001 - a logging callback must never kill the job
                    log.debug("on_line callback failed", exc_info=True)

    def monitor() -> None:
        try:
            p = psutil.Process(proc.pid)
        except psutil.NoSuchProcess:
            return
        while not stop_monitor.is_set():
            try:
                rss = p.memory_info().rss + sum(c.memory_info().rss for c in p.children(recursive=True))
                peak["rss"] = max(peak["rss"], rss)
            except psutil.Error:
                pass
            stop_monitor.wait(0.25)

    t_read = threading.Thread(target=reader, daemon=True)
    t_mon = threading.Thread(target=monitor, daemon=True)
    t_read.start()
    t_mon.start()

    timed_out = cancelled = False
    while proc.poll() is None:
        if cancel_event is not None and cancel_event.is_set():
            cancelled = True
            _kill_tree(proc.pid)
            break
        if time.monotonic() - start > timeout_s:
            timed_out = True
            _kill_tree(proc.pid)
            break
        time.sleep(0.05)
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)
    t_read.join(timeout=5)
    stop_monitor.set()
    t_mon.join(timeout=2)
    return ProcessResult(
        returncode=proc.returncode, duration_s=time.monotonic() - start, timed_out=timed_out,
        cancelled=cancelled, peak_rss_bytes=peak["rss"] or None, tail=list(tail),
    )


def run_capture(args: Sequence[str], *, timeout_s: float = 20) -> tuple[int | None, str]:
    """Run a short probe command (e.g. --version / --help) and return (returncode, combined output)."""
    argv = validate_args(args)
    try:
        cp = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=timeout_s, shell=False, stdin=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None, ""
    return cp.returncode, (cp.stdout or "") + (cp.stderr or "")


__all__ = ["ProcessResult", "os", "run_capture", "run_process", "validate_args"]
