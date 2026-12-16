"""Consent-driven, isolated installation of optional local quantization tools."""
from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import zipfile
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


class Exl2ToolSetup:
    """Consent-driven CUDA-only ExLlamaV2 setup, isolated from ITQAN's CPU Python."""
    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = settings.data_dir / "tools" / "exllamav2"
        self.env = self.root / "venv"
        self.python = self.env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        self.source = self.root / "source"
        self.state_path = self.root / "setup.json"
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None

    def _load(self) -> dict[str, Any]:
        try: return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError): return {}

    def _save(self, **updates: Any) -> dict[str, Any]:
        with self._lock:
            state = self._load(); state.update(updates); state["updated_at"] = datetime.now(UTC).isoformat()
            self.root.mkdir(parents=True, exist_ok=True)
            temp = self.state_path.with_suffix(".tmp")
            temp.write_text(json.dumps(state, indent=2), encoding="utf-8"); os.replace(temp, self.state_path)
            return state

    def status(self) -> dict[str, Any]:
        from .hardware import detect_hardware
        gpu = detect_hardware().cuda_available
        state = self._load()
        if state.get("phase") == "installing" and (self._worker is None or not self._worker.is_alive()):
            state = self._save(phase="failed", progress=0, message="Setup was interrupted. Retry to continue.", error="Previous setup process did not finish.")
        installed = False
        if gpu and self.python.is_file() and (self.source / "convert.py").is_file():
            try:
                check = subprocess.run([str(self.python), "-c", "import torch, exllamav2; print(torch.cuda.is_available())"], capture_output=True, text=True, timeout=15)
                installed = check.returncode == 0 and check.stdout.strip().lower() == "true"
            except (OSError, subprocess.SubprocessError): pass
        if installed and state.get("phase") != "installing":
            state = self._save(installed=True, phase="ready", progress=100, message="ExLlamaV2 CUDA converter is ready.", error=None)
        if not gpu:
            phase = "gpu-required"; message = "No NVIDIA CUDA GPU is detected. EXL2 cannot run on CPU; no GPU packages were downloaded."
        elif installed:
            phase = "ready"; message = state.get("message", "ExLlamaV2 CUDA converter is ready.")
        else:
            phase = state.get("phase", "not-installed"); message = state.get("message", "Install the isolated CUDA converter when ready.")
        return {"id": "exllamav2", "name": "EXL2 converter", "installed": installed,
                "phase": phase, "progress": state.get("progress", 0), "supports_cpu": False,
                "supports": ["EXL2"], "gpu_available": gpu, "message": message,
                "version": state.get("version"), "error": state.get("error"), "log": state.get("log", [])[-20:]}

    def start(self) -> dict[str, Any]:
        current = self.status()
        if not current["gpu_available"] or current["installed"] or current["phase"] == "installing": return current
        self._save(installed=False, phase="installing", progress=1, message="Preparing isolated CUDA converter…", error=None, log=[])
        self._worker = threading.Thread(target=self._install, name="itqan-exl2-setup", daemon=True)
        self._worker.start()
        return self.status()

    def _install(self) -> None:
        logs: list[str] = []
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            install_env={**os.environ}
            if os.name == "nt":
                winget=shutil.which("winget")
                cuda_home=Path(os.environ.get("ProgramFiles",r"C:\Program Files")) / "NVIDIA GPU Computing Toolkit" / "CUDA" / "v12.6"
                nvcc=cuda_home / "bin" / "nvcc.exe"
                vswhere=Path(os.environ.get("ProgramFiles(x86)",r"C:\Program Files (x86)")) / "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
                has_cpp=False
                if vswhere.is_file():
                    check_vs=subprocess.run([str(vswhere),"-latest","-products","*","-requires","Microsoft.VisualStudio.Component.VC.Tools.x86.x64","-property","installationPath"],capture_output=True,text=True,timeout=20)
                    has_cpp=check_vs.returncode==0 and bool(check_vs.stdout.strip())
                needs_cuda=not nvcc.is_file()
                needs_cpp=not has_cpp
                if needs_cuda or needs_cpp:
                    if not winget: raise RuntimeError("Windows needs CUDA Toolkit 12.6 and Visual Studio 2022 C++ Build Tools to compile EXL2, but winget is unavailable. Install App Installer and retry.")
                    installations=[]
                    if needs_cuda: installations.append(("Installing CUDA Toolkit 12.6",[winget,"install","--id","Nvidia.CUDA","--exact","--version","12.6","--silent","--accept-source-agreements","--accept-package-agreements"]))
                    if needs_cpp: installations.append(("Installing Visual Studio 2022 C++ Build Tools",[winget,"install","--id","Microsoft.VisualStudio.2022.BuildTools","--exact","--silent","--accept-source-agreements","--accept-package-agreements","--override","--wait --quiet --norestart --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"]))
                    for index,(label,command) in enumerate(installations):
                        self._save(phase="installing",progress=2+index*12,message=label+" (Windows may request administrator approval)…",log=logs[-20:])
                        result=subprocess.run(command,cwd=str(self.root),capture_output=True,text=True,timeout=3600)
                        logs.extend((result.stdout+"\n"+result.stderr).splitlines()[-20:]); logs=logs[-50:]
                        if result.returncode: raise RuntimeError(f"{label} failed (winget {result.returncode}). {result.stderr[-1000:]}")
                if not nvcc.is_file(): raise RuntimeError("CUDA Toolkit 12.6 was not found after its installer completed. Restart Windows if the installer requested it, then retry.")
                install_env["CUDA_HOME"]=str(cuda_home); install_env["CUDA_PATH"]=str(cuda_home)
                install_env["PATH"]=str(cuda_home / "bin")+os.pathsep+install_env.get("PATH","")
            commands: list[tuple[str, list[str]]] = []
            if not self.python.is_file(): commands.append(("Creating isolated Python environment", [sys.executable, "-m", "venv", str(self.env)]))
            commands.extend([
                ("Installing CUDA-enabled PyTorch", [str(self.python), "-m", "pip", "install", "--disable-pip-version-check", "--index-url", "https://download.pytorch.org/whl/cu126", "torch"]),
                ("Installing Parquet calibration support", [str(self.python), "-m", "pip", "install", "--disable-pip-version-check", "pyarrow"]),
            ])
            if not (self.source / "convert.py").is_file():
                self._save(phase="installing", progress=45, message="Downloading official ExLlamaV2 converter source…", log=logs)
                archive = self.root / "source.zip"
                request = __import__("urllib.request", fromlist=["urlopen"])
                url = "https://codeload.github.com/turboderp-org/exllamav2/zip/refs/heads/master"
                with request.urlopen(url, timeout=120) as response, archive.open("wb") as target: shutil.copyfileobj(response, target)
                extracted = self.root / "extract"
                shutil.rmtree(extracted, ignore_errors=True); extracted.mkdir(parents=True)
                with zipfile.ZipFile(archive) as zf: zf.extractall(extracted)
                candidates = list(extracted.glob("exllamav2-*/convert.py"))
                if not candidates: raise RuntimeError("Official source archive did not contain convert.py.")
                if self.source.exists(): shutil.rmtree(self.source)
                os.replace(candidates[0].parent, self.source)
                archive.unlink(missing_ok=True); shutil.rmtree(extracted, ignore_errors=True)
            commands.append(("Building and installing ExLlamaV2 CUDA extensions", [str(self.python), "-m", "pip", "install", "--disable-pip-version-check", "-e", str(self.source)]))
            for index, (label, command) in enumerate(commands):
                self._save(phase="installing", progress=min(85, 48 + index * 12), message=label, log=logs[-20:])
                proc = subprocess.Popen(command, cwd=str(self.root), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        text=True, bufsize=1, env={**install_env, "PIP_DISABLE_PIP_VERSION_CHECK": "1"})
                out: queue.Queue[str | None] = queue.Queue()
                def reader() -> None:
                    try:
                        assert proc.stdout is not None
                        for line in proc.stdout: out.put(line.rstrip())
                    finally: out.put(None)
                threading.Thread(target=reader, daemon=True).start(); finished = False
                while proc.poll() is None or not finished:
                    try: line = out.get(timeout=0.3)
                    except queue.Empty: continue
                    if line is None: finished = True
                    elif line:
                        logs.append(line[-1000:]); logs = logs[-50:]
                        if len(logs) % 4 == 0: self._save(log=logs[-20:])
                if proc.wait() != 0:
                    detail = next((s for s in reversed(logs) if "error" in s.lower()), "Installer exited with a non-zero status.")
                    raise RuntimeError(f"{label} failed: {detail}. CUDA Toolkit and Visual Studio C++ Build Tools may be required on Windows.")
            verify = subprocess.run([str(self.python), "-c", "import torch, exllamav2; print(torch.cuda.is_available()); print(getattr(exllamav2, '__version__', 'installed'))"],
                                    capture_output=True, text=True, timeout=45)
            lines = verify.stdout.strip().splitlines()
            if verify.returncode or len(lines) < 2 or lines[0].lower() != "true": raise RuntimeError("Installed ExLlamaV2 could not initialize CUDA. Check the NVIDIA driver and CUDA build compatibility.")
            self._save(installed=True, phase="ready", progress=100, message=f"ExLlamaV2 CUDA converter ready · {lines[1]}", version=lines[1], error=None, log=logs[-20:])
        except Exception as exc:
            self._save(installed=False, phase="failed", progress=0, message="EXL2 setup failed. Review details and retry after installing the missing GPU build tools.", error=str(exc), log=logs[-20:])


def exl2_setup_from_request(request) -> Exl2ToolSetup:
    tool = getattr(request.app.state, "exl2_tool_setup", None)
    if tool is None:
        tool = Exl2ToolSetup(request.app.state.settings)
        request.app.state.exl2_tool_setup = tool
    return tool


class OllamaInstallerSetup:
    """Downloads the official Windows installer only after an explicit UI action."""
    installer_url = "https://ollama.com/download/OllamaSetup.exe"
    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = settings.data_dir / "tools" / "ollama-installer"
        self.installer = self.root / "OllamaSetup.exe"
        self.state_path = self.root / "setup.json"
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None

    def _load(self) -> dict[str, Any]:
        try: return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError): return {}

    def _save(self, **updates: Any) -> dict[str, Any]:
        with self._lock:
            state=self._load(); state.update(updates); state["updated_at"]=datetime.now(UTC).isoformat()
            self.root.mkdir(parents=True, exist_ok=True)
            temp=self.state_path.with_suffix(".tmp"); temp.write_text(json.dumps(state, indent=2), encoding="utf-8"); os.replace(temp,self.state_path)
            return state

    def status(self) -> dict[str, Any]:
        state=self._load()
        if state.get("phase")=="downloading" and (self._worker is None or not self._worker.is_alive()):
            state=self._save(phase="failed", progress=0, message="Installer download was interrupted. Retry to continue.", error="Previous download did not finish.")
        located=shutil.which("ollama")
        local=Path(os.environ.get("LOCALAPPDATA", ""))
        candidates=([Path(located)] if located else []) + [local / "Programs" / "Ollama" / "ollama.exe", local / "Ollama" / "ollama.exe"]
        installed=any(path.is_file() for path in candidates)
        return {"id":"ollama-installer", "name":"Ollama for Windows", "installed":installed,
                "phase":"installed" if installed else state.get("phase", "not-downloaded"),
                "progress":state.get("progress",0), "message":("Ollama is installed; ITQAN starts its local service automatically." if installed else state.get("message", "Download and open the official Ollama installer when you want to use Ollama.")),
                "error":state.get("error"), "bytes_downloaded":state.get("bytes_downloaded",0)}

    def start(self) -> dict[str, Any]:
        current=self.status()
        if current["installed"] or current["phase"]=="downloading": return current
        if self.installer.is_file():
            subprocess.Popen([str(self.installer)],cwd=str(self.root),close_fds=True)
            self._save(phase="installer-open",progress=100,message="Ollama setup is open. Finish its installer; ITQAN will start Ollama automatically after installation.",error=None)
            return self.status()
        self._save(phase="downloading",progress=0,message="Downloading the official Ollama installer…",error=None,bytes_downloaded=0)
        self._worker=threading.Thread(target=self._download_and_open,name="itqan-ollama-installer",daemon=True); self._worker.start()
        return self.status()

    def _download_and_open(self) -> None:
        partial=self.installer.with_suffix(".download")
        try:
            from urllib.request import Request, urlopen
            self.root.mkdir(parents=True,exist_ok=True)
            request=Request(self.installer_url,headers={"User-Agent":"ITQAN-Local-Setup"})
            with urlopen(request,timeout=60) as response:
                final_host=response.geturl().split("/",3)[2].lower()
                if final_host not in {"ollama.com","www.ollama.com","github.com","objects.githubusercontent.com","release-assets.githubusercontent.com"}:
                    raise RuntimeError("The download redirected outside Ollama's official site and GitHub release hosting.")
                total=int(response.headers.get("Content-Length",0) or 0); received=0
                with partial.open("wb") as output:
                    while chunk:=response.read(1024*1024):
                        output.write(chunk); received+=len(chunk)
                        progress=min(95,int(received*95/total)) if total else 0
                        self._save(phase="downloading",progress=progress,message="Downloading the official Ollama installer…",bytes_downloaded=received)
            os.replace(partial,self.installer)
            with self.installer.open("rb") as downloaded:
                if downloaded.read(2) != b"MZ": raise RuntimeError("Downloaded file is not a Windows installer executable.")
            if os.name == "nt":
                verify_env={**os.environ,"ITQAN_OLLAMA_INSTALLER":str(self.installer)}
                signature=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",
                    "$s=Get-AuthenticodeSignature -LiteralPath $env:ITQAN_OLLAMA_INSTALLER; if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'Ollama') { exit 2 }"] ,
                    capture_output=True,text=True,timeout=30,env=verify_env)
                if signature.returncode != 0: raise RuntimeError("The downloaded setup did not have a valid Ollama publisher signature; it was not opened.")
            self._save(phase="launching",progress=100,message="Opening Ollama setup. Complete its Windows installer once; ITQAN will start Ollama next launch.",bytes_downloaded=received,error=None)
            subprocess.Popen([str(self.installer)],cwd=str(self.root),close_fds=True)
            self._save(phase="installer-open",progress=100,message="Ollama setup is open. Finish its installer; ITQAN will start Ollama automatically after installation.",bytes_downloaded=received,error=None)
        except Exception as exc:
            partial.unlink(missing_ok=True)
            self.installer.unlink(missing_ok=True)
            self._save(phase="failed",progress=0,message="Ollama installer setup could not start.",error=str(exc))


def ollama_setup_from_request(request) -> OllamaInstallerSetup:
    tool=getattr(request.app.state,"ollama_installer_setup",None)
    if tool is None:
        tool=OllamaInstallerSetup(request.app.state.settings); request.app.state.ollama_installer_setup=tool
    return tool
