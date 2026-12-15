"""Builds a tiny but real Hugging Face-format Llama checkpoint (random weights) without needing torch:
config.json + model.safetensors (F16) + SentencePiece tokenizer.model + tokenizer_config.json."""
from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np
import sentencepiece as spm
from safetensors.numpy import save_file


def _train_tokenizer(out_dir: Path, vocab_size: int = 400) -> int:
    rnd = random.Random(0)
    words = ["hello", "world", "the", "quick", "brown", "fox", "jumps", "over", "lazy", "dog", "model", "forge", "token", "data", "local"]
    corpus = out_dir / "corpus.txt"
    corpus.write_text("\n".join(" ".join(rnd.choice(words) for _ in range(12)) for _ in range(800)))
    spm.SentencePieceTrainer.train(
        input=str(corpus), model_prefix=str(out_dir / "tokenizer"), vocab_size=vocab_size, model_type="bpe",
        byte_fallback=True, unk_id=0, bos_id=1, eos_id=2, pad_id=-1, hard_vocab_limit=False, minloglevel=2)
    corpus.unlink()
    (out_dir / "tokenizer.vocab").unlink(missing_ok=True)
    return spm.SentencePieceProcessor(model_file=str(out_dir / "tokenizer.model")).get_piece_size()


def make_tiny_hf_llama(out_dir: Path, *, hidden: int = 256, inter: int = 512, layers: int = 2, heads: int = 4, seed: int = 0,
                       tokenizer: bool = True) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    vocab = _train_tokenizer(out_dir) if tokenizer else 400
    cfg = {"architectures": ["LlamaForCausalLM"], "model_type": "llama", "hidden_size": hidden, "intermediate_size": inter,
           "num_hidden_layers": layers, "num_attention_heads": heads, "num_key_value_heads": heads, "vocab_size": vocab,
           "max_position_embeddings": 128, "rms_norm_eps": 1e-5, "rope_theta": 10000.0, "torch_dtype": "float16",
           "bos_token_id": 1, "eos_token_id": 2, "tie_word_embeddings": False, "hidden_act": "silu"}
    (out_dir / "config.json").write_text(json.dumps(cfg, indent=2))
    if tokenizer:
        (out_dir / "tokenizer_config.json").write_text(json.dumps(
            {"tokenizer_class": "LlamaTokenizer", "bos_token": "<s>", "eos_token": "</s>", "unk_token": "<unk>", "add_bos_token": True}))
    rng = np.random.default_rng(seed)

    def mat(r: int, c: int) -> np.ndarray:
        return (rng.standard_normal((r, c)) * 0.02).astype(np.float16)

    t = {"model.embed_tokens.weight": mat(vocab, hidden), "model.norm.weight": np.ones(hidden, np.float16), "lm_head.weight": mat(vocab, hidden)}
    for i in range(layers):
        p = f"model.layers.{i}."
        for n in ("q", "k", "v", "o"):
            t[f"{p}self_attn.{n}_proj.weight"] = mat(hidden, hidden)
        t[f"{p}mlp.gate_proj.weight"] = mat(inter, hidden)
        t[f"{p}mlp.up_proj.weight"] = mat(inter, hidden)
        t[f"{p}mlp.down_proj.weight"] = mat(hidden, inter)
        t[f"{p}input_layernorm.weight"] = np.ones(hidden, np.float16)
        t[f"{p}post_attention_layernorm.weight"] = np.ones(hidden, np.float16)
    save_file(t, str(out_dir / "model.safetensors"), metadata={"format": "pt"})
    return out_dir
