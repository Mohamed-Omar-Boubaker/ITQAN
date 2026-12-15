"""Download and prepare a balanced MMLU test subset for paired GGUF evaluation.

Uses the official Hendrycks et al. test archive (MIT-licensed). Prompts and
reference answer letters are written as the JSONL format accepted by LLMForge.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import random
import re
import sys
import tarfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

SOURCE_URL = "https://people.eecs.berkeley.edu/~hendrycks/data.tar"
SOURCE_REPOSITORY = "https://github.com/hendrycks/test"
MAX_EXAMPLES = 2000


def configured_data_root(project_root: Path) -> Path:
    value = os.environ.get("LLMFORGE_DATA_DIR")
    if not value:
        config = project_root / "deployment" / "windows" / "config.env"
        if config.is_file():
            for line in config.read_text(encoding="utf-8-sig").splitlines():
                match = re.match(r"^LLMFORGE_DATA_DIR=(.*)$", line)
                if match:
                    value = match.group(1).strip().strip('"')
                    break
    if not value:
        value = str(Path.home() / "LLMForgeData")
    return Path(os.path.expandvars(value)).expanduser().resolve()


def parse_test_archive(archive_bytes: bytes) -> dict[str, list[dict[str, str]]]:
    subjects: dict[str, list[dict[str, str]]] = {}
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:*") as archive:
        members = [m for m in archive.getmembers() if m.isfile() and m.name.lower().endswith(".csv")]
        for member in members:
            parts = PurePosixPath(member.name.replace("\\", "/")).parts
            if "test" not in {part.lower() for part in parts[:-1]}:
                continue
            stem = PurePosixPath(member.name).stem
            subject = re.sub(r"_test$", "", stem, flags=re.IGNORECASE)
            stream = archive.extractfile(member)
            if stream is None:
                continue
            rows: list[dict[str, str]] = []
            text = io.TextIOWrapper(stream, encoding="utf-8-sig", newline="")
            for row in csv.reader(text):
                # Original MMLU test rows are: question, four options, answer letter.
                if len(row) < 6:
                    continue
                answer = row[-1].strip().upper()
                if answer not in {"A", "B", "C", "D"}:
                    continue
                question = row[0].strip()
                choices = [choice.strip() for choice in row[1:5]]
                if question and all(choices):
                    rows.append({"question": question, "choices": choices, "answer": answer})
            if rows:
                subjects[subject] = rows
    if not subjects:
        raise ValueError("The archive contained no valid MMLU test CSV files.")
    return subjects


def balanced_sample(subjects: dict[str, list[dict[str, str]]], count: int, seed: int) -> list[tuple[str, dict[str, str]]]:
    total = sum(len(rows) for rows in subjects.values())
    if count > total:
        raise ValueError(f"Requested {count} examples but the archive contains only {total} test examples.")
    rng = random.Random(seed)
    shuffled = {name: list(rows) for name, rows in subjects.items()}
    for rows in shuffled.values():
        rng.shuffle(rows)
    names = sorted(shuffled)
    selected: list[tuple[str, dict[str, str]]] = []
    cursor = {name: 0 for name in names}
    while len(selected) < count:
        for name in names:
            index = cursor[name]
            if index < len(shuffled[name]):
                selected.append((name, shuffled[name][index]))
                cursor[name] += 1
                if len(selected) == count:
                    break
    return selected


def build_jsonl(selected: list[tuple[str, dict[str, str]]]) -> bytes:
    lines: list[str] = []
    for index, (subject, row) in enumerate(selected, start=1):
        label = subject.replace("_", " ")
        options = "\n".join(f"{letter}. {choice}" for letter, choice in zip("ABCD", row["choices"], strict=True))
        prompt = (
            f"Answer this multiple-choice question about {label}. "
            "Choose the correct option and reply with only its letter (A, B, C, or D). Do not explain. /no_think\n\n"
            f"Question: {row['question']}\n{options}\nAnswer:"
        )
        lines.append(json.dumps({
            "id": f"mmlu-{subject}-{index:04d}",
            "prompt": prompt,
            "task_type": "choice_accuracy",
            "reference": row["answer"],
        }, ensure_ascii=False))
    return ("\n".join(lines) + "\n").encode("utf-8")


def retag_existing_jsonl(source: Path) -> tuple[bytes, int]:
    """Convert an already prepared MMLU JSONL file without redownloading it."""
    records: list[dict[str, object]] = []
    with source.open("r", encoding="utf-8-sig") as stream:
        for line_number, raw in enumerate(stream, 1):
            if not raw.strip():
                continue
            row = json.loads(raw)
            if not isinstance(row, dict) or not isinstance(row.get("prompt"), str):
                raise ValueError(f"Line {line_number} must contain a JSON object with a prompt.")
            answer = row.get("reference")
            if not isinstance(answer, str) or answer.strip().upper() not in {"A", "B", "C", "D"}:
                raise ValueError(f"Line {line_number} must have an A, B, C, or D reference.")
            row["task_type"] = "choice_accuracy"
            row["reference"] = answer.strip().upper()
            records.append(row)
    if not records:
        raise ValueError("The input JSONL contains no evaluation rows.")
    payload = ("\n".join(json.dumps(row, ensure_ascii=False) for row in records) + "\n").encode("utf-8")
    return payload, len(records)


def download_archive() -> bytes:
    request = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "LLMForge-MMLU-Evaluation-Prep/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--examples", type=int, default=500, help="Balanced test examples (default: 500; maximum: 2000)")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic subject-balanced sample seed")
    parser.add_argument("--data-dir", type=Path, help="Override the configured LLMForge data directory")
    parser.add_argument("--archive", type=Path, help="Use an existing official data.tar archive instead of downloading")
    parser.add_argument("--retag-existing", type=Path,
                        help="Convert an existing MMLU JSONL to choice_accuracy without downloading the archive")
    args = parser.parse_args()
    if not 1 <= args.examples <= MAX_EXAMPLES:
        parser.error(f"--examples must be between 1 and {MAX_EXAMPLES}.")

    project_root = Path(__file__).resolve().parent.parent
    data_root = (args.data_dir or configured_data_root(project_root)).expanduser().resolve()
    try:
        datasets_dir = data_root / "datasets"
        datasets_dir.mkdir(parents=True, exist_ok=True)
        if args.retag_existing:
            source = args.retag_existing
            if not source.is_absolute():
                source = data_root / source
            output, count = retag_existing_jsonl(source)
            dataset_name = f"{source.stem}-choice.jsonl"
            dataset = "MMLU existing subset (choice_accuracy retagged)"
            source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
            subjects_available = None
            subjects_sampled = None
        else:
            print(f"Reading official MMLU test data ({SOURCE_URL})…", flush=True)
            archive_bytes = args.archive.read_bytes() if args.archive else download_archive()
            subjects = parse_test_archive(archive_bytes)
            selected = balanced_sample(subjects, args.examples, args.seed)
            output = build_jsonl(selected)
            count = len(selected)
            dataset_name = f"mmlu-test-{count}.jsonl"
            dataset = "MMLU test subset"
            source_hash = hashlib.sha256(archive_bytes).hexdigest()
            subjects_available = len(subjects)
            subjects_sampled = len({subject for subject, _ in selected})
        dataset_path = datasets_dir / dataset_name
        dataset_path.write_bytes(output)

        metadata = {
            "dataset": dataset,
            "source_repository": SOURCE_REPOSITORY,
            "source_archive_url": SOURCE_URL,
            "license": "MIT",
            "split": "test",
            "examples": count,
            "subjects_available": subjects_available,
            "subjects_sampled": subjects_sampled,
            "seed": args.seed,
            "sha256": hashlib.sha256(output).hexdigest(),
            "source_sha256": source_hash,
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "note": "Public benchmark results may be affected by training-data contamination; use this paired run to estimate the quantization delta, not as a contamination-free capability claim.",
        }
        metadata_path = dataset_path.with_suffix(".metadata.json")
        metadata_path.write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )
    except Exception as exc:
        print(f"Could not prepare MMLU evaluation data: {exc}", file=sys.stderr)
        return 1

    print(f"Prepared {count} examples with choice_accuracy scoring.")
    print(f"Dataset path in LLMForge: datasets/{dataset_path.name}")
    print(f"SHA-256: {metadata['sha256']}")
    print(f"Metadata: {metadata_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
