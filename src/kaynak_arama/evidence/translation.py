"""Pinned offline Turkish to English query translation."""
from hashlib import sha256
import json
from pathlib import Path

class Translator:
    def __init__(self, directory):
        spec = json.loads(Path(__file__).with_name("translation.json").read_text())
        for name, digest in spec["sha256"].items():
            file = Path(directory) / name
            if file.is_symlink() or sha256(file.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Translation model checksum failed: {name}")
        import torch
        from transformers import MarianMTModel, MarianTokenizer
        torch.set_num_threads(4)
        self.torch = torch
        self.tokenizer = MarianTokenizer.from_pretrained(directory, local_files_only=True)
        self.model = MarianMTModel.from_pretrained(directory, local_files_only=True, weights_only=True).eval()

    def english(self, text):
        batch = self.tokenizer([text], return_tensors="pt")
        if batch.input_ids.shape[1] > 512:
            raise ValueError("Translation input exceeds 512 tokens")
        with self.torch.inference_mode():
            tokens = self.model.generate(**batch, num_beams=4, max_length=128, do_sample=False)
        result = self.tokenizer.batch_decode(tokens, skip_special_tokens=True)[0].strip()
        if not result:
            raise ValueError("Empty translation")
        return result


