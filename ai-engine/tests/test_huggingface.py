"""Hub download against an in-process FAKE Hugging Face Hub (httpx.MockTransport) that serves real bytes with real
SHA-256 digests. Verifies our protocol handling, safety checks and pipeline; it is not evidence about the live Hub."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.settings import Settings
from app.main import create_app
from tests.conftest import needs_converter
from tests.helpers import wait_job

SHA = "a" * 40
LFS_SUFFIX = (".safetensors", ".gguf")


class FakeHub:
    def __init__(self, repo: str, files: dict[str, bytes], *, status: int = 200, gated=False, extra: list[dict] | None = None,
                 corrupt: str | None = None, truncate: str | None = None, slow: bool = False):
        self.repo, self.files, self.status, self.gated, self.extra = repo, files, status, gated, extra or []
        self.corrupt, self.truncate, self.slow = corrupt, truncate, slow
        self.auth: list[str | None] = []
        self.sent = 0

    def siblings(self):
        out = []
        for n, b in self.files.items():
            s = {"rfilename": n, "size": len(b)}
            if n.endswith(LFS_SUFFIX):
                s["lfs"] = {"sha256": hashlib.sha256(b).hexdigest(), "size": len(b)}
            out.append(s)
        return out + self.extra

    def __call__(self, req: httpx.Request) -> httpx.Response:
        self.auth.append(req.headers.get("authorization"))
        path = req.url.path
        if path == f"/api/models/{self.repo}/revision/main":
            if self.status != 200:
                return httpx.Response(self.status, json={"error": "x"})
            return httpx.Response(200, json={"sha": SHA, "siblings": self.siblings(), "gated": self.gated, "private": False,
                                             "cardData": {"license": "apache-2.0"}, "tags": ["license:apache-2.0"]})
        m = re.fullmatch(rf"/{self.repo}/resolve/{SHA}/(.+)", path)
        if m and m.group(1) in self.files:
            name = m.group(1)
            data = self.files[name]
            if name == self.corrupt:
                data = bytes([data[0] ^ 1]) + data[1:]
            if name == self.truncate:
                data = data[:-10]
            return httpx.Response(200, content=self._stream(data))
        return httpx.Response(404)

    def _stream(self, data: bytes):
        step = 256 * 1024 if not self.slow else 4096
        for i in range(0, len(data), step):
            self.sent += 1
            yield data[i:i + step]
            if self.slow:
                time.sleep(0.01)


def tree_files(d: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted(d.iterdir()) if p.is_file()}


def make(data_dir: Path, hub: FakeHub, **kw) -> TestClient:
    s = Settings(data_dir=data_dir, llama_cpp_dir=data_dir / "none", llama_cpp_convert_script=None, converter_python=None, **kw)
    return TestClient(create_app(s, hub_transport=httpx.MockTransport(hub)))


@pytest.fixture
def repo_files(tiny_hf: Path) -> dict[str, bytes]:
    f = tree_files(tiny_hf)
    f["README.md"] = b"# readme"
    f[".gitattributes"] = b"*.safetensors filter=lfs"
    f["pytorch_model.bin"] = b"\x80pickle"
    return f


def body(hub: FakeHub, total: int | None = None, **kw) -> dict:
    return {"repo_id": hub.repo, "job_id": kw.pop("job_id", "hf-00001"), "confirmed_total_bytes": total if total is not None else 0, **kw}


def test_preview_selects_only_what_is_needed(data_dir, repo_files):
    hub = FakeHub("org/tiny", repo_files, extra=[{"rfilename": "onnx/model.onnx", "size": 5}])
    with make(data_dir, hub) as c:
        p = c.post("/api/hf/preview", json={"repo_id": "org/tiny"}).json()
    names = {f["name"] for f in p["files"]}
    assert names == {"config.json", "tokenizer.model", "tokenizer_config.json", "model.safetensors"}
    assert p["commit_sha"] == SHA and p["license"] == "apache-2.0" and p["requires_internet"] is True
    assert p["total_bytes"] == sum(f["size"] for f in p["files"]) and p["fits_on_disk"]
    assert any(".bin files" in w for w in p["warnings"])


def test_download_requires_exact_confirmation(data_dir, repo_files):
    hub = FakeHub("org/tiny", repo_files)
    with make(data_dir, hub) as c:
        total = c.post("/api/hf/preview", json={"repo_id": "org/tiny"}).json()["total_bytes"]
        r = c.post("/api/hf/download", json=body(hub, total - 1))
        assert r.status_code == 422 and r.json()["code"] == "DOWNLOAD_NOT_CONFIRMED" and r.json()["details"]["total_bytes"] == total
        assert hub.sent == 0 and not (data_dir / "models" / "huggingface").exists()      # nothing downloaded without consent


def test_download_verifies_and_publishes_atomically(data_dir, repo_files, tiny_hf):
    hub = FakeHub("org/tiny", repo_files)
    with make(data_dir, hub) as c:
        total = c.post("/api/hf/preview", json={"repo_id": "org/tiny"}).json()["total_bytes"]
        assert c.post("/api/hf/download", json=body(hub, total)).status_code == 202
        j = wait_job(c, "hf-00001")
        assert j["status"] == "SUCCEEDED", j
        r = j["result"]
        dest = Path(r["path"])
        assert dest == data_dir.resolve() / "models" / "huggingface" / "org--tiny"
        assert r["commit_sha"] == SHA and r["license"] == "apache-2.0" and r["info"]["format"] == "SAFETENSORS" and r["info"]["complete"]
        assert all(f["sha256_verified"] for f in r["files"])
        assert tree_files(dest) == {k: v for k, v in tree_files(tiny_hf).items()}      # byte-identical, nothing extra
        assert not list(dest.parent.glob(".*partial*")) and not (data_dir / "jobs" / "hf-00001" / "work").exists()
        again = c.post("/api/hf/download", json=body(hub, total, job_id="hf-00002"))
        assert again.status_code == 409 and again.json()["code"] == "DESTINATION_EXISTS"


@pytest.mark.parametrize("fault,code", [("corrupt", "HF_CHECKSUM_MISMATCH"), ("truncate", "HF_SIZE_MISMATCH")])
def test_bad_downloads_fail_and_leave_nothing(data_dir, repo_files, fault, code):
    hub = FakeHub("org/tiny", repo_files, **{fault: "model.safetensors"})
    with make(data_dir, hub) as c:
        total = c.post("/api/hf/preview", json={"repo_id": "org/tiny"}).json()["total_bytes"]
        c.post("/api/hf/download", json=body(hub, total))
        j = wait_job(c, "hf-00001")
        assert j["status"] == "FAILED" and j["error_code"] == code
        assert not (data_dir / "models" / "huggingface" / "org--tiny").exists()


def test_cancel_mid_download(data_dir, tiny_hf):
    files = tree_files(tiny_hf)
    files["model.safetensors"] = files["model.safetensors"] * 4        # make it big enough to cancel mid-way
    hub = FakeHub("org/slow", files, slow=True)
    with make(data_dir, hub) as c:
        total = c.post("/api/hf/preview", json={"repo_id": "org/slow"}).json()["total_bytes"]
        c.post("/api/hf/download", json=body(hub, total))
        while hub.sent < 5:
            time.sleep(0.01)
        c.post("/api/jobs/hf-00001/cancel")
        assert wait_job(c, "hf-00001", 30)["status"] == "CANCELLED"
        assert not (data_dir / "models" / "huggingface" / "org--slow").exists()


def test_unsafe_filenames_rejected(data_dir, repo_files):
    hub = FakeHub("org/tiny", repo_files)
    with make(data_dir, hub) as c:
        r = c.post("/api/hf/preview", json={"repo_id": "org/tiny", "files": ["config.json"]})
        assert r.status_code == 200
        hub.extra = [{"rfilename": "../evil.safetensors", "size": 3}]
        r = c.post("/api/hf/preview", json={"repo_id": "org/tiny", "files": ["../evil.safetensors"]})
        assert r.status_code == 422 and r.json()["code"] == "HF_UNSAFE_FILENAME"


@pytest.mark.parametrize("repo", ["../x/y", "a/b/c", "a b/c", "", "-x/y", "x/..", "a;b/c"])
def test_repo_ids_validated(data_dir, repo_files, repo):
    with make(data_dir, FakeHub("org/tiny", repo_files)) as c:
        assert c.post("/api/hf/preview", json={"repo_id": repo}).status_code == 422


def test_insufficient_disk_refused_even_when_confirmed(data_dir, repo_files):
    hub = FakeHub("org/huge", repo_files)
    hub.files = dict(repo_files)
    orig = hub.siblings
    hub.siblings = lambda: [{**s, "size": 10**15, **({"lfs": {"sha256": "0" * 64, "size": 10**15}} if "lfs" in s else {})} for s in orig()]
    with make(data_dir, hub) as c:
        p = c.post("/api/hf/preview", json={"repo_id": "org/huge"}).json()
        assert p["fits_on_disk"] is False
        r = c.post("/api/hf/download", json=body(hub, p["total_bytes"]))
        assert r.status_code == 422 and r.json()["code"] == "INSUFFICIENT_DISK"


@pytest.mark.parametrize("status,code", [(401, "HF_AUTH_REQUIRED"), (403, "HF_GATED"), (404, "HF_NOT_FOUND")])
def test_hub_errors_are_actionable(data_dir, repo_files, status, code):
    with make(data_dir, FakeHub("org/tiny", repo_files, status=status)) as c:
        r = c.post("/api/hf/preview", json={"repo_id": "org/tiny"})
        assert r.json()["code"] == code


def test_offline_is_reported_as_needing_internet(data_dir):
    def down(request):
        raise httpx.ConnectError("no network")
    s = Settings(data_dir=data_dir, llama_cpp_dir=data_dir / "n")
    with TestClient(create_app(s, hub_transport=httpx.MockTransport(down))) as c:
        r = c.post("/api/hf/preview", json={"repo_id": "org/tiny"})
        assert r.status_code == 503 and r.json()["code"] == "HF_UNREACHABLE" and "internet" in r.json()["message"]


def test_gguf_repo_requires_explicit_choice(data_dir, tiny_gguf):
    files = {"m-Q8_0.gguf": tiny_gguf.read_bytes(), "m-F16.gguf": tiny_gguf.read_bytes() + b"\0", "README.md": b"x"}
    hub = FakeHub("org/ggufs", files)
    with make(data_dir, hub) as c:
        r = c.post("/api/hf/preview", json={"repo_id": "org/ggufs"})
        assert r.json()["code"] == "HF_SELECT_FILES" and {g["name"] for g in r.json()["details"]["gguf_files"]} == set(files) - {"README.md"}
        p = c.post("/api/hf/preview", json={"repo_id": "org/ggufs", "files": ["m-Q8_0.gguf"]}).json()
        assert p["kind"] == "gguf"
        c.post("/api/hf/download", json=body(hub, p["total_bytes"], files=["m-Q8_0.gguf"], job_id="hf-gguf-1"))
        j = wait_job(c, "hf-gguf-1")
        assert j["status"] == "SUCCEEDED" and j["result"]["info"]["format"] == "GGUF" and j["result"]["primary_path"].endswith("m-Q8_0.gguf")


def test_token_is_sent_but_never_leaked(data_dir, repo_files):
    secret = "hf_SECRET_token_123"
    hub = FakeHub("org/tiny", repo_files)
    with make(data_dir, hub, hf_token=secret) as c:
        p = c.post("/api/hf/preview", json={"repo_id": "org/tiny"})
        total = p.json()["total_bytes"]
        c.post("/api/hf/download", json=body(hub, total))
        j = wait_job(c, "hf-00001")
        logs = c.get("/api/jobs/hf-00001/logs").text
        assert set(hub.auth) == {f"Bearer {secret}"}
        assert secret not in p.text and secret not in json.dumps(j) and secret not in logs
        assert secret not in repr(c.app.state.settings)
    hub2 = FakeHub("org/tiny", repo_files)
    with make(data_dir, hub2) as c:
        c.post("/api/hf/preview", json={"repo_id": "org/tiny"})
        assert set(hub2.auth) == {None}                                  # no token configured -> no Authorization header


@needs_converter
def test_full_chain_hub_to_quantized_gguf(data_dir, repo_files, settings):
    """download (verified) -> real convert_hf_to_gguf.py -> real llama-quantize, all via the HTTP API."""
    hub = FakeHub("org/tiny", repo_files)
    app = create_app(settings, hub_transport=httpx.MockTransport(hub))
    with TestClient(app) as c:
        total = c.post("/api/hf/preview", json={"repo_id": "org/tiny"}).json()["total_bytes"]
        c.post("/api/hf/download", json=body(hub, total))
        dl = wait_job(c, "hf-00001")
        assert dl["status"] == "SUCCEEDED"
        out_dir = data_dir / "models" / "chain"
        c.post("/api/operations/execute", json={
            "path": dl["result"]["path"], "engine_id": "llamacpp", "operation_id": "convert_and_quantize_hf",
            "config": {"quant_type": "Q8_0", "intermediate_type": "f16"}, "output": {"dir": str(out_dir), "filename": "tiny-Q8_0.gguf"}, "job_id": "chain-001"})
        j = wait_job(c, "chain-001", 240)
        assert j["status"] == "SUCCEEDED", j
        assert j["result"]["output_info"]["quantization"] == "Q8_0" and j["result"]["output_info"]["architecture"] == "llama"
        # and the downloaded original is still byte-identical to what the Hub served
        assert tree_files(Path(dl["result"]["path"])) == {k: v for k, v in repo_files.items() if k in {"config.json", "tokenizer.model", "tokenizer_config.json", "model.safetensors"}}
