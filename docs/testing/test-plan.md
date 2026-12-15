# Test plan

This document gives a safe order for developers and maintainers. Do not start expensive model evaluations just to smoke-test a code edit; use unit tests or the tiny fixture where appropriate. Preserve the user's model/data directory. The full product contract is [the master build prompt](../../MASTER_BUILD_PROMPT.md), and current evidence is in [the acceptance matrix](acceptance-matrix.md).

## 1. Static and unit checks

Run from each project component:

```powershell
# frontend/
npm ci
npm run typecheck
npm run lint
npm test
npm run build

# ai-engine/
python -m ruff check app tests
python -m pytest -q

# backend/ with JDK 21 and Maven
mvn -B verify
```

For a clean-source backend check, remove or move only the `backend/target` build output in a disposable checkout, then build from source. Do not do this against the live project checkout unless preserving a recovery point. The feature work added schema versions and user-facing paths after the last completed verification; use a clean build and applied PostgreSQL migrations to catch source/schema mismatches.

CI definition: [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml); tag-based Windows packaging is defined in [`.github/workflows/release.yml`](../../.github/workflows/release.yml). The presence of either workflow is not evidence of a successful hosted run.

## 2. Local service smoke test

1. Run `deployment/windows/check-environment.ps1` and record OS, Java, Python, Node, Maven, PostgreSQL, and optional tool versions.
2. Start from the Windows shortcut or documented launcher; confirm the services bind to loopback and the launcher opens only after health succeeds.
3. Check `GET http://127.0.0.1:8080/api/v1/system/health` for backend, database, and Python engine health.
4. Verify the browser uses Java `/api/v1`; it must not call Python port `8001` directly.
5. Stop using the supplied stop script, inspect that only owned service processes stop, and start again. Verify existing model/job/result records remain.

The last two lifecycle steps are acceptance tests, not currently accepted evidence.

## 3. Model registry and capability cases

Use a small legally distributable model or instruct the operator to provide one. Verify a valid single-file GGUF, an invalid/truncated GGUF, an HF directory with multiple Safetensors shards, an unsupported architecture, missing tool, and missing optional runtime. Check checksums, shard counts, clear reasons, disk estimates, and no unexpected weight downloads. Do not ship model weights in the source archive.

## 4. Optimization cases

With a compatible installed llama.cpp, validate a supported quantization request, inspect the execution plan, run a small model, verify a distinct output ID/checksum and parent lineage, and compare the source file hash before/after. Exercise insufficient disk, cancellation, tool error, and a collision/never-overwrite case. Confirm failed/cancelled staging output is not registered as ready. Record actual tool/build version. Do not expose arbitrary shell arguments.

## 5. Evaluation and benchmark cases

Use the [paired generation runbook](generation-evaluation.md). Begin with the included three-row smoke JSONL for wiring only. For scientific comparison, use representative held-out prompts, same prompt/settings/seed/runtime/hardware, multiple repetitions where feasible, and report sample size, uncertainty, hashes, tool version, and limits. Do not repeat the already completed 50-question MMLU run unless explicitly requested.

Run perplexity only with an applicable base-style text model and supported tool. Run benchmarks only with actual available runtime tooling; compare mean/median/stddev/p95 only when sample count supports them. Mark GPU/TTFT/resource fields unavailable if not measured.

## 6. External integration cases

- **Ollama absent:** health/status should show a clear unavailable state; core local model workflows should still work.
- **Ollama present:** query tags/show, pull a user-selected tag with streaming progress/error/cancel, and verify the integration never deletes or overwrites unrelated Ollama content.
- **Hugging Face:** preview revision, selected files, license/gating, exact bytes and disk; confirm; download to staging; cancel/fail; verify checksums and only then register the artifact.
- **Offline:** after packages/tools/models are installed, disconnect network and exercise supported local import, quantization, inference/evaluation, job history, and restart paths.

## 7. Release acceptance

1. Recount empty source modules after feature work. Empty `__init__.py` package markers are intentional; any other zero-byte source file must be implemented or verified unused and removed before a clean source build.
2. Run all local suites and a current CI workflow; add/run browser E2E coverage for direct routes, job details/dashboard, comparison/export, error states, and key forms.
3. Test clean Windows installation, ownership-safe start/stop, restart persistence, absent/present optional services, and offline workflows.
4. Rebuild `dist-release/LLMForge-Windows.zip` after the final source changes. Inspect it for current frontend/JAR, docs and config templates and verify it excludes model weights, secrets, native binaries, caches, and runtime data.
5. Refresh the release report with versions, commands, tested workflows, exclusions, and every unrun criterion. Do not claim full completion while any required acceptance item remains untested.
