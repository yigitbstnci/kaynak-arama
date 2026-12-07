"""Pinned E5 CPU encoder. Heavy libraries load only when encoding is needed."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from .errors import SourceSearchError


def pinned_spec():
    return json.loads(Path(__file__).with_name("model_spec.json").read_text(encoding="utf-8"))


def default_model_dir():
    return Path.home() / ".cache" / "kaynak-arama" / "models" / pinned_spec()["revision"]


def get_encoder(model_dir=None):
    configured = model_dir or os.environ.get("KAYNAK_ARAMA_MODEL_DIR")
    return E5Encoder(Path(configured).expanduser() if configured else default_model_dir())


class E5Encoder:
    def __init__(self, model_dir):
        self.model_dir = Path(model_dir)
        self._manifest = pinned_spec()
        fields = ("repo", "revision", "backend", "dimension", "native_max_tokens", "pooling",
                  "normalize_embeddings", "device", "weights_dtype", "trust_remote_code")
        self.spec = {name: self._manifest[name] for name in fields}
        self.spec.update(query_prefix="query: ", document_prefix="passage: ")
        self.model = self.tokenizer = None
        self.last_truncated = 0

    def _verify_files(self):
        if not self.model_dir.is_dir():
            raise SourceSearchError("MODEL_NOT_FOUND", "Pinned model directory not found; prepare it first.")
        for entry in self._manifest["files"]:
            path = self.model_dir / entry["repository_path"]
            expected = entry.get("bytes", entry.get("expected_bytes"))
            try:
                if not path.is_file() or path.is_symlink() or path.stat().st_size != expected:
                    raise SourceSearchError("MODEL_NOT_FOUND", "Pinned model file is missing or has the wrong size.")
                digest = hashlib.sha256()
                with path.open("rb") as stream:
                    for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                        digest.update(block)
                if digest.hexdigest() != entry["sha256"]:
                    raise SourceSearchError("MODEL_LOAD_FAILED", "Pinned model file checksum mismatch.")
            except OSError as exc:
                raise SourceSearchError("MODEL_NOT_FOUND", "Pinned model file cannot be read.") from exc

    def _load(self):
        if self.model is not None:
            return
        self._verify_files()
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer
            torch.set_num_threads(4)
            self.tokenizer = AutoTokenizer.from_pretrained(
                str(self.model_dir), local_files_only=True, trust_remote_code=False)
            self.model = AutoModel.from_pretrained(
                str(self.model_dir), local_files_only=True, trust_remote_code=False,
                use_safetensors=True, dtype=torch.float32).to("cpu").float().eval()
            if int(self.model.config.hidden_size) != self.spec["dimension"]:
                raise ValueError("Pinned model dimension mismatch")
        except Exception as exc:
            self.model = self.tokenizer = None
            raise SourceSearchError("MODEL_LOAD_FAILED", "Pinned CPU model could not be loaded.") from exc

    def encode(self, texts, role="document"):
        if isinstance(texts, str) or role not in {"document", "query"}:
            raise SourceSearchError("MODEL_LOAD_FAILED", "Encoder requires text rows and a valid role.")
        texts = list(texts)
        if not all(isinstance(text, str) for text in texts):
            raise SourceSearchError("MODEL_LOAD_FAILED", "Encoder input must contain strings.")
        import numpy as np
        self.last_truncated = 0
        if not texts:
            return np.empty((0, self.spec["dimension"]), dtype=np.float32)
        self._load()
        import torch
        prefix = self.spec["query_prefix"] if role == "query" else self.spec["document_prefix"]
        vectors = []
        batch_size = 1 if role == "query" else 32
        try:
            for offset in range(0, len(texts), batch_size):
                batch = [prefix + text for text in texts[offset:offset + batch_size]]
                lengths = self.tokenizer(batch, truncation=False, padding=False,
                                         return_length=True)["length"]
                self.last_truncated += sum(length > self.spec["native_max_tokens"] for length in lengths)
                encoded = self.tokenizer(batch, padding=True, truncation=True,
                                         max_length=self.spec["native_max_tokens"], return_tensors="pt")
                with torch.inference_mode():
                    hidden = self.model(**encoded).last_hidden_state
                    mask = encoded["attention_mask"].unsqueeze(-1)
                    pooled = (hidden * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1)
                    pooled = torch.nn.functional.normalize(pooled, p=2, dim=1)
                vectors.append(pooled.cpu().numpy().astype(np.float32))
            return np.concatenate(vectors, axis=0)
        except SourceSearchError:
            raise
        except Exception as exc:
            raise SourceSearchError("MODEL_LOAD_FAILED", "CPU embedding failed.") from exc
