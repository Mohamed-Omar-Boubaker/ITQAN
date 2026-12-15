from __future__ import annotations

import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.adapters.base.model_info import ModelFormat, ModelInfo
from app.core.errors import EngineError
from app.evaluation import generation
from app.evaluation.generation import (
    _score,
    _Server,
    _summarize,
    load_generation_dataset,
    validate_generation,
)


def test_load_generation_dataset_checks_hash_and_applies_deterministic_reservoir(data_dir: Path):
    path = data_dir / "eval.jsonl"
    path.write_text("\n".join(json.dumps({"id": str(i), "prompt": f"Q{i}", "task_type": "human_review"}) for i in range(20)), encoding="utf-8")
    first = load_generation_dataset(data_dir, "eval.jsonl", 5, seed=19)
    second = load_generation_dataset(data_dir, "eval.jsonl", 5, seed=19)

    assert first[1] == second[1]
    assert [row["id"] for row in first[2]] == [row["id"] for row in second[2]]
    assert len(first[2]) == 5
    assert first[3] == 20


def test_load_generation_dataset_rejects_invalid_rows(data_dir: Path):
    (data_dir / "eval.jsonl").write_text('{"id":"a","prompt":"Q","task_type":"unknown"}\n', encoding="utf-8")
    with pytest.raises(EngineError, match="JSONL is invalid"):
        load_generation_dataset(data_dir, "eval.jsonl", None)


@pytest.mark.parametrize(("task", "output", "reference", "expected"), [
    ("exact_match", "The Answer!", "the answer", 1.0),
    ("choice_accuracy", " D\n\nTo solve this problem, the answer is C", "D", 1.0),
    ("choice_accuracy", "The answer is C. Final answer: B", "B", 1.0),
    ("choice_accuracy", "<think>Maybe A.</think> Answer: D", "D", 1.0),
    ("choice_accuracy", "The answer is C", "B", 0.0),
    ("token_f1", "red blue", "blue green", 0.5),
    ("json_valid", '{"ok": true}', None, 1.0),
    ("human_review", "anything", None, None),
])
def test_score_uses_task_specific_metric(task: str, output: str, reference: str | None, expected: float | None):
    row = {"task_type": task, "reference": reference, "required_keys": ["ok"]}
    assert _score(row, output) == (task, expected)


def test_load_generation_dataset_validates_multiple_choice_reference(data_dir: Path):
    (data_dir / "eval.jsonl").write_text(
        json.dumps({"id": "bad-choice", "prompt": "Pick one", "task_type": "choice_accuracy", "reference": "E"}) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(EngineError, match="reference must be A, B, C, or D"):
        load_generation_dataset(data_dir, "eval.jsonl", None)


def test_summary_reports_sample_interval_reproducibly():
    a = _summarize([0.0, 0.5, 1.0], seed=42)
    b = _summarize([0.0, 0.5, 1.0], seed=42)
    assert a == b
    assert a["n"] == 3
    assert a["mean"] == 0.5
    assert a["p95"] == 1.0
    assert a["ci95"][0] <= a["mean"] <= a["ci95"][1]


def test_generation_preflight_does_not_reject_a_small_full_dataset(data_dir: Path):
    models = [ModelInfo(format=ModelFormat.GGUF, root_path=f"{i}.gguf", primary_path=f"{i}.gguf", is_directory=False) for i in range(3)]
    config = {"dataset_path": "eval.jsonl", "context_length": 512, "max_new_tokens": 32,
              "repetitions": 1, "seed": 42, "temperature": 0, "top_p": 0.95,
              "top_k": 40, "threads": 1, "save_samples": False}

    clean = validate_generation(type("S", (), {})(), Path("llama-server"), models, config)

    assert clean["dataset_path"] == "eval.jsonl"
    dataset = data_dir / "eval.jsonl"
    dataset.write_text("\n".join(json.dumps({"prompt": "Q", "task_type": "human_review"}) for _ in range(10)), encoding="utf-8")
    assert len(load_generation_dataset(data_dir, clean["dataset_path"], None)[2]) == 10


def test_generation_server_logs_model_primary_path_without_nonexistent_path_attribute(tmp_path: Path, monkeypatch):
    model_path = tmp_path / "model.gguf"
    model = ModelInfo(format=ModelFormat.GGUF, root_path=str(model_path), primary_path=str(model_path), is_directory=False)
    log_messages: list[str] = []

    class FakeProcess:
        pid = 987_654_321
        stopped = False

        def __init__(self, *args, **kwargs):
            pass

        def poll(self):
            return 0 if self.stopped else None

        def terminate(self):
            self.stopped = True

        def wait(self, timeout=None):
            self.stopped = True
            return 0

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def get(self, *args, **kwargs):
            return SimpleNamespace(status_code=200)

        def close(self):
            pass

    monkeypatch.setattr(generation.subprocess, "Popen", FakeProcess)
    monkeypatch.setattr(generation.httpx, "Client", FakeClient)
    ctx = generation.JobContext("job-12345678", tmp_path, lambda level, message: log_messages.append(message),
                                lambda percent, stage: None, threading.Event(), timeout_s=1)
    server = _Server(ctx, tmp_path / "llama-server.exe", model, {"context_length": 512, "threads": 1},
                     tmp_path / "logs" / "server.log")

    with server:
        assert server.process is not None
    assert any(str(model_path) in message for message in log_messages)
