"""Offline extractive QA abstention experiment; no generation or API calls.

A max-window span-minus-null logit margin is a ranking statistic, not a
probability or verified answer. SQuAD2 training provides no Turkish guarantee.
A negative decision concerns only supplied candidate texts, never the archive.
Heavy optional dependencies are imported only by explicit load()/score().
"""
from __future__ import annotations

from copy import deepcopy
import math
from pathlib import Path

from kaynak_arama.runtime import configure_torch_threads


class LocalDecisionError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _error(code, message):
    raise LocalDecisionError(code, message)


def _finite(value, name):
    try:
        valid = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)
    except OverflowError:
        valid = False
    if not valid:
        _error("INVALID_NUMBER", f"{name} must be a finite number")
    return value


def _integer(value, name, minimum=1):
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        _error("INVALID_ARGUMENTS", f"{name} must be an integer >= {minimum}")


def _span_key(span):
    return (span["source_id"], span["start"], span["end"])


def decode_window(start_logits, end_logits, offsets, context_mask, *, null_index,
                  source_id, source_text, source_start=0, max_answer_tokens=30,
                  window_index=0):
    """Exact bounded-span maximum over this window's contiguous context tokens.

    No top-k logit shortcut: every start/end pair of at most max_answer_tokens
    is visited. Query/special/padding tokens cannot form or bridge spans. Token
    offsets index Python Unicode code points in source_text; source_start is
    added only to returned global offsets, never to literal slice coordinates.
    """
    _integer(max_answer_tokens, "max_answer_tokens")
    _integer(source_start, "source_start", 0)
    size = len(start_logits)
    if not size or any(len(values) != size for values in (end_logits, offsets, context_mask)):
        _error("INVALID_LOGITS", "logit/mask/offset lengths differ")
    if isinstance(null_index, bool) or not isinstance(null_index, int) or not 0 <= null_index < size:
        _error("INVALID_LOGITS", "null token index is invalid")
    if not isinstance(source_text, str) or not isinstance(source_id, str) or not source_id:
        _error("INVALID_SOURCES", "source id and text must be strings")
    for value in [*start_logits, *end_logits]:
        _finite(value, "logit")
    valid = []
    for i, offset in enumerate(offsets):
        if (not isinstance(offset, (tuple, list)) or len(offset) != 2
                or any(isinstance(x, bool) or not isinstance(x, int) for x in offset)):
            _error("INVALID_OFFSETS", "offsets must be integer pairs")
        start, end = offset
        if context_mask[i] and not 0 <= start <= end <= len(source_text):
            _error("INVALID_OFFSETS", "context offsets are outside source text")
        valid.append(bool(context_mask[i]) and i != null_index and end > start)
    best = None
    for start in range(size):
        if not valid[start]:
            continue
        left = offsets[start][0]
        for end in range(start, min(size, start + max_answer_tokens)):
            if not valid[end]:
                break
            right = offsets[end][1]
            if end > start and offsets[end][0] < offsets[end - 1][0]:
                _error("INVALID_OFFSETS", "context token offsets are not ordered")
            if right <= left:
                continue
            value = start_logits[start] + end_logits[end]
            _finite(value, "span score")
            # The source and its base offset are constant within a window.
            # Break ties on local offsets and slice only the winning span.
            if best is None or value > best[0] or (value == best[0] and (left, right) < best[1:]):
                best = (value, left, right)
    if best is None:
        _error("NO_CONTEXT_TOKENS", "window has no nonempty context token span")
    score, left, right = best
    span = {"source_id": source_id, "text": source_text[left:right],
            "start": source_start + left, "end": source_start + right}
    null_score = start_logits[null_index] + end_logits[null_index]
    margin = score - null_score
    _finite(null_score, "null score")
    _finite(margin, "span-null margin")
    return {"source_id": source_id, "window_index": window_index, "best_span": span,
            "span_score": score, "null_score": null_score, "margin": margin}


def _winner(windows):
    return min(windows, key=lambda window: (-window["margin"],
               _span_key(window["best_span"]), window["window_index"]))


def decide(raw, *, threshold):
    """Use strict margin > threshold; equality abstains. Never change raw.

    This model has no native uncertain class; errors are exceptions, not an
    invented unsupported prediction. Accepted spans remain unverified evidence.
    """
    _finite(threshold, "threshold")
    if not isinstance(raw, dict) or raw.get("status") != "scored":
        _error("INVALID_RECORD", "expected a scored local QA record")
    score = _finite(raw.get("score"), "raw score")
    span = raw.get("best_span")
    if not isinstance(span, dict) or not isinstance(span.get("text"), str) or not span["text"]:
        _error("INVALID_RECORD", "expected a nonempty literal best span")
    supported = score > threshold
    return {"status": "sufficient_evidence" if supported else "insufficient_evidence",
            "score": score, "threshold": threshold,
            "best_span": deepcopy(span) if supported else None,
            "reason_code": "span_above_null_threshold" if supported else "span_not_above_null_threshold",
            "semantic_evidence_verified": False}


class LocalAnswerability:
    def __init__(self, model_dir, *, max_length=384, stride=128,
                 max_answer_tokens=30, batch_size=8):
        for name, value in (("max_length", max_length), ("max_answer_tokens", max_answer_tokens),
                            ("batch_size", batch_size)):
            _integer(value, name)
        _integer(stride, "stride", 0)
        if stride >= max_length:
            _error("INVALID_ARGUMENTS", "stride must be less than max_length")
        self.model_dir = Path(model_dir)
        self.max_length, self.stride = max_length, stride
        self.max_answer_tokens, self.batch_size = max_answer_tokens, batch_size
        self.tokenizer = self.model = self._torch = self.metadata = None

    def load(self):
        if self.metadata is not None:
            return deepcopy(self.metadata)
        if not self.model_dir.is_dir():
            _error("MODEL_NOT_FOUND", "local QA model directory does not exist")
        try:
            import torch
            import transformers
            from transformers import AutoModelForQuestionAnswering, AutoTokenizer
            configure_torch_threads(torch)
            tokenizer = AutoTokenizer.from_pretrained(str(self.model_dir), use_fast=True,
                                                       local_files_only=True, trust_remote_code=False)
            if not tokenizer.is_fast:
                _error("TOKENIZER_NOT_FAST", "QA overflow offsets require a fast tokenizer")
            model = AutoModelForQuestionAnswering.from_pretrained(
                str(self.model_dir), local_files_only=True, trust_remote_code=False,
                dtype=torch.float32).to(device="cpu", dtype=torch.float32).eval()
        except LocalDecisionError:
            raise
        except Exception as exc:
            raise LocalDecisionError("MODEL_LOAD_FAILED", f"offline QA load failed: {type(exc).__name__}") from exc
        self.tokenizer, self.model, self._torch = tokenizer, model, torch
        self.metadata = {"backend": "transformers-direct-qa", "model_dir": str(self.model_dir),
                         "device": "cpu", "dtype": "float32", "is_fast": True,
                         "torch_version": torch.__version__, "transformers_version": transformers.__version__,
                         "max_length": self.max_length, "stride": self.stride,
                         "max_answer_tokens": self.max_answer_tokens, "batch_size": self.batch_size,
                         "aggregation": "max window span-minus-null margin", "score_is_probability": False}
        return deepcopy(self.metadata)

    def unload(self):
        self.tokenizer = self.model = self._torch = self.metadata = None

    def score(self, question, sources):
        if not isinstance(question, str) or not question.strip():
            _error("INVALID_QUERY", "question must be a nonblank string")
        if not isinstance(sources, list) or not 1 <= len(sources) <= 5:
            _error("INVALID_SOURCES", "one to five separate source texts required")
        for source in sources:
            if not isinstance(source, dict) or set(source) - {"source_id", "text", "start"}:
                _error("INVALID_SOURCES", "sources accept only source_id/text/optional start; no labels/scores")
            if any(not isinstance(source.get(k), str) or not source[k].strip() for k in ("source_id", "text")):
                _error("INVALID_SOURCES", "source id/text must be nonblank strings")
            _integer(source.get("start", 0), "source start", 0)
        if len({source["source_id"] for source in sources}) != len(sources):
            _error("INVALID_SOURCES", "duplicate source ids")
        self.load()
        try:
            encoded = self.tokenizer([question] * len(sources), [source["text"] for source in sources],
                                     truncation="only_second", max_length=self.max_length, stride=self.stride,
                                     return_overflowing_tokens=True, return_offsets_mapping=True,
                                     padding=True, return_tensors="pt")
            mapping = encoded["overflow_to_sample_mapping"].tolist()
            offsets = encoded["offset_mapping"].tolist()
            ids = encoded["input_ids"].tolist()
            attention = encoded["attention_mask"].tolist()
            null_id = self.tokenizer.cls_token_id
            if null_id is None:
                null_id = self.tokenizer.bos_token_id
            if null_id is None:
                _error("INVALID_TOKENIZER", "tokenizer lacks a CLS/BOS null token")
            windows = []
            for begin in range(0, len(mapping), self.batch_size):
                end = min(len(mapping), begin + self.batch_size)
                inputs = {key: encoded[key][begin:end] for key in self.tokenizer.model_input_names if key in encoded}
                with self._torch.inference_mode():
                    output = self.model(**inputs)
                starts = output.start_logits.detach().cpu().tolist()
                ends = output.end_logits.detach().cpu().tolist()
                if len(starts) != end - begin or len(ends) != end - begin:
                    _error("INVALID_LOGITS", "model returned wrong window count")
                for local, feature in enumerate(range(begin, end)):
                    sample = mapping[feature]
                    if not isinstance(sample, int) or not 0 <= sample < len(sources):
                        _error("INVALID_TOKENIZER", "invalid overflow sample mapping")
                    source = sources[sample]
                    sequence_ids = encoded.sequence_ids(feature)
                    mask = [seq == 1 and bool(attention[feature][i]) for i, seq in enumerate(sequence_ids)]
                    if null_id not in ids[feature]:
                        _error("INVALID_TOKENIZER", "window lacks CLS/BOS null token")
                    windows.append(decode_window(starts[local], ends[local], offsets[feature], mask,
                                   null_index=ids[feature].index(null_id), source_id=source["source_id"],
                                   source_text=source["text"], source_start=source.get("start", 0),
                                   max_answer_tokens=self.max_answer_tokens, window_index=feature))
            if not windows or {window["source_id"] for window in windows} != {s["source_id"] for s in sources}:
                _error("NO_CONTEXT_TOKENS", "not every source produced a context window")
        except LocalDecisionError:
            raise
        except Exception as exc:
            raise LocalDecisionError("QA_SCORING_FAILED", f"QA tokenization/inference failed: {type(exc).__name__}") from exc
        best = _winner(windows)
        per_source = [_winner([window for window in windows if window["source_id"] == source_id])
                      for source_id in sorted(source["source_id"] for source in sources)]
        return {"status": "scored", "question": question, "source_count": len(sources),
                "feature_count": len(windows), "score": best["margin"],
                "best_span": deepcopy(best["best_span"]), "windows": windows,
                "sources": deepcopy(per_source)}
