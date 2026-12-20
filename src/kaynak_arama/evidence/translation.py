"""Pinned offline Turkish to English query translation."""
from __future__ import annotations

from pathlib import Path
from pickle import UnpicklingError

from kaynak_arama.assets import PreparationError, prepare_model
from kaynak_arama.runtime import configure_torch_threads


class Translator:
    def __init__(self, directory):
        self.directory = Path(directory)
        if not self.directory.is_dir():
            raise FileNotFoundError(f"Translation model directory not found: {self.directory}")
        try:
            prepare_model(self.directory, model="translation", download=False)
        except PreparationError as exc:
            raise ValueError(f"Translation model checksum failed: {exc}") from exc
        import torch
        from transformers import MarianMTModel, MarianTokenizer
        configure_torch_threads(torch)
        self.torch = torch
        self.tokenizer = MarianTokenizer.from_pretrained(self.directory, local_files_only=True)
        try:
            self.model = MarianMTModel.from_pretrained(self.directory, local_files_only=True, weights_only=True).eval()
        except UnpicklingError as exc:
            raise ValueError("Marian weights could not be loaded safely. Check the [preserve] dependencies.") from exc

    def english(self, text):
        if self.model is None or self.tokenizer is None:
            raise RuntimeError("Translation model is unloaded")
        batch = self.tokenizer([text], return_tensors="pt")
        if batch.input_ids.shape[1] > 512:
            raise ValueError("Translation input exceeds 512 tokens")
        with self.torch.inference_mode():
            tokens = self.model.generate(**batch, num_beams=4, max_length=128, do_sample=False)
        result = self.tokenizer.batch_decode(tokens, skip_special_tokens=True)[0].strip()
        if not result:
            raise ValueError("Empty translation")
        return result

    def unload(self):
        self.model = None
        self.tokenizer = None
