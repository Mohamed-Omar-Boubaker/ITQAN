# Project scripts

Scripts in this folder support reproducible packaging and evaluation-data preparation; they are not the long-running service itself.

| Script | Purpose | Inputs and outputs |
| --- | --- | --- |
| `build-release.ps1` / `build-release.sh` | Build frontend and backend, assemble `dist-release/LLMForge-Windows.zip`, exclude weights and local runtime data. | Source tree + installed build tools → generated release archive. |
| `prepare-mmlu-evaluation.py` | Convert an already downloaded public MMLU archive into a deterministic, balanced local evaluation JSONL and metadata. | Explicit archive path and seed/sample parameters → local prepared dataset. |
| `dev-start.ps1` / `dev-start.sh` | Convenience development startup, separate from the packaged launcher. | Local service configuration. |

## Use cases

The release maintainer's packaging use case and the data-preparation operator's use case are in [developer scripts and CI](../docs/architecture/use-cases.md#7-developer-scripts-and-ci) and [Windows lifecycle](../docs/architecture/use-cases.md#6-windows-lifecycle-and-release). The dataset preparation helper does not download model weights and does not run model evaluations on its own.

## Safety and reproducibility

Inspect commands and local environment configuration before execution. The release must omit model artifacts, local secrets, virtual environments, caches, and native runtime binaries. MMLU preparation should record source, seed, selection metadata, and checksum so the downstream run can report its dataset provenance. Rebuilding a release archive is a packaging action; it does not complete clean-machine release acceptance.
