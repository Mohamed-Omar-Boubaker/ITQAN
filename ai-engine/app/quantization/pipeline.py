"""Shared pipeline steps: run a tool step with real progress, then validate -> checksum -> atomic publish."""
from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path

from ..adapters.base.model_info import ModelInfo
from ..adapters.gguf.adapter import GgufAdapter
from ..core.errors import EngineError, JobCancelled
from ..core.process_runner import ProcessResult, run_process
from ..engines.base.engine import JobContext
from ..engines.base.operation import OutputTarget
from ..utils.files import atomic_publish
from ..utils.hashing import sha256_file


def run_step(ctx: JobContext, name: str, args: list[str], *, progress_re: re.Pattern[str] | None = None,
             span: tuple[float, float] = (0.0, 100.0),
             on_output: Callable[[str], None] | None = None) -> ProcessResult:
    ctx.log("INFO", f"$ {' '.join(args)}")
    ctx.progress(None if progress_re is None else span[0], name)
    lo, hi = span

    def on_line(line: str) -> None:
        ctx.log("INFO", line)
        if on_output is not None:
            on_output(line)
        if progress_re is not None and (m := progress_re.search(line)):
            cur, total = int(m.group(1)), int(m.group(2))
            if total > 0:
                ctx.progress(lo + (hi - lo) * min(cur, total) / total, name)

    res = run_process(args, timeout_s=ctx.timeout_s, cwd=ctx.workspace, on_line=on_line,
                      cancel_event=ctx.cancel_event, low_priority=ctx.low_priority)
    if res.cancelled:
        raise JobCancelled()
    if res.timed_out:
        raise EngineError("PROCESS_TIMEOUT", f"Step '{name}' exceeded the time limit.", status=500)
    if res.returncode != 0:
        raise EngineError("PROCESS_FAILED", f"Step '{name}' failed with exit code {res.returncode}.",
                          details={"returncode": res.returncode, "tail": res.tail[-40:]}, status=500)
    return res


def finalize_gguf(ctx: JobContext, staging_file: Path, output: OutputTarget, final_path: Path) -> tuple[ModelInfo, str]:
    """Validate the staged GGUF, checksum it, and publish atomically. A failed validation leaves nothing behind."""
    ctx.progress(None, "Validating output")
    if not staging_file.is_file():
        raise EngineError("OUTPUT_MISSING", "The tool finished but produced no output file.", status=500)
    info = GgufAdapter().inspect(staging_file)
    if info.has_errors or not info.complete:
        msgs = "; ".join(f.message for f in info.findings if f.level == "error")
        raise EngineError("OUTPUT_INVALID", f"Produced file failed GGUF validation: {msgs}", status=500)
    ctx.progress(None, "Computing checksum")
    checksum = sha256_file(staging_file)
    if ctx.cancel_event.is_set():
        raise JobCancelled()
    ctx.progress(None, "Publishing output")
    atomic_publish(staging_file, final_path, overwrite=output.overwrite, tag=ctx.job_id[:8])
    return GgufAdapter().inspect(final_path), checksum
