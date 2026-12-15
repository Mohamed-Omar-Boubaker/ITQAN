from __future__ import annotations

import sys
import threading
import time

import pytest

from app.core.errors import EngineError
from app.core.process_runner import run_process, validate_args

PY = sys.executable


def test_streams_lines_and_exit_code():
    seen: list[str] = []
    r = run_process([PY, "-c", "print('a'); print('b')"], timeout_s=20, on_line=seen.append)
    assert r.returncode == 0 and seen == ["a", "b"] and r.peak_rss_bytes


def test_nonzero_exit_reported():
    assert run_process([PY, "-c", "import sys; sys.exit(3)"], timeout_s=20).returncode == 3


def test_timeout_kills():
    r = run_process([PY, "-c", "import time; time.sleep(30)"], timeout_s=0.5)
    assert r.timed_out and r.duration_s < 15


def test_cancel_kills_promptly():
    ev = threading.Event()
    threading.Timer(0.5, ev.set).start()
    t0 = time.monotonic()
    r = run_process([PY, "-c", "import time; time.sleep(30)"], timeout_s=60, cancel_event=ev)
    assert r.cancelled and time.monotonic() - t0 < 15


@pytest.mark.parametrize("bad", ["python -c 'x'", [], ["relative-exe"], [PY, "a\x00b"], [123]])
def test_rejects_unsafe_commands(bad):
    with pytest.raises(EngineError):
        validate_args(bad)


def test_shell_metacharacters_are_inert():
    out: list[str] = []
    run_process([PY, "-c", "import sys; print(sys.argv[1])", "x; echo PWNED && $(id)"], timeout_s=20, on_line=out.append)
    assert out == ["x; echo PWNED && $(id)"]
