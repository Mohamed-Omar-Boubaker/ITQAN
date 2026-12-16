"""Isolated GPTQModel CPU worker. The AI service never imports its heavy Torch stack."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--engine", choices=("gptq", "awq"), required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    settings = json.loads(Path(args.config).read_text(encoding="utf-8"))

    import torch
    if torch.cuda.is_available():
        print("CUDA is visible; this ITQAN workflow intentionally pins execution to CPU.", flush=True)
    from gptqmodel import AWQConfig, BACKEND, CalibrationConfig, GPTQConfig, GPTQModel

    bits = int(settings["bits"])
    group_size = int(settings["group_size"])
    config = GPTQConfig(bits=bits, group_size=group_size, sym=True, desc_act=False) if args.engine == "gptq" else AWQConfig(bits=bits, group_size=group_size, sym=False)
    backend_name = "GPTQ_TORCH" if args.engine == "gptq" else "AWQ_TORCH"
    backend = getattr(BACKEND, backend_name, None)
    if backend is None:
        raise RuntimeError(f"Installed GPTQModel does not expose the portable CPU backend {backend_name}.")

    samples = settings.get("samples")
    if not isinstance(samples, list) or len(samples) < 2:
        raise ValueError("At least two representative calibration text samples are required.")
    Path(args.output).mkdir(parents=True, exist_ok=True)
    print(f"Loading source checkpoint on CPU ({args.engine.upper()} {bits}-bit, group size {group_size}).", flush=True)
    model = GPTQModel.load(args.source, quantize_config=config, device="cpu", trust_remote_code=False)
    max_length = int(settings["context_length"])
    print(f"Tokenizing {len(samples)} calibration samples (maximum {max_length} tokens).", flush=True)
    tokenized = [model.tokenizer(text, truncation=True, max_length=max_length, return_tensors="pt") for text in samples]
    print(f"Quantizing with backend {backend_name}.", flush=True)
    model.quantize(CalibrationConfig(dataset=tokenized, batch_size=1), backend=backend)
    print("Saving quantized checkpoint.", flush=True)
    model.save(args.output)
    print(f"Saved output to {args.output}.", flush=True)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        raise
