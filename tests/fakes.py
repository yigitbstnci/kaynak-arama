"""Deterministic in-memory model fakes for unit and transport tests."""
from __future__ import annotations

from copy import deepcopy
import os

from kaynak_arama.evidence.qa import LocalDecisionError


class FixtureEncoder:
    spec = {"repo": "test/kaynak-arama-fixture", "revision": "1", "backend": "fixture", "dimension": 2}

    def encode(self, texts, role="document"):
        return [[1.0, 0.0] for _ in texts]


class FixtureQA:
    def __init__(self, margin=None):
        self.margin, self.calls = margin, []

    def score(self, question, sources):
        self.calls.append(deepcopy((question, sources)))
        if question == "__error__":
            raise LocalDecisionError("QA_SCORING_FAILED", "Fixture QA failed.")
        if question == "__noise__":
            print("fixture Python noise", flush=True)
            os.write(1, b"fixture native noise\n")
        scored = []
        for index, source in enumerate(sources):
            text = source["text"]
            answer, margin = next(
                ((word, value) for word, value in (("2010", 3.0), ("Mira", 2.0), ("Lale", -1.0)) if word in text),
                (text[:1], -2.0),
            )
            start = text.index(answer)
            span = {"source_id": source["source_id"], "text": answer, "start": start, "end": start + len(answer)}
            scored.append({
                "source_id": source["source_id"],
                "window_index": index,
                "best_span": span,
                "margin": margin if self.margin is None else self.margin,
                "span_score": margin,
                "null_score": 0.0,
            })
        best = min(
            scored,
            key=lambda item: (
                -item["margin"],
                item["source_id"],
                item["best_span"]["start"],
                item["best_span"]["end"],
                item["window_index"],
            ),
        )
        return {
            "status": "scored",
            "question": question,
            "source_count": len(sources),
            "score": best["margin"],
            "best_span": deepcopy(best["best_span"]),
            "sources": scored,
            "windows": deepcopy(scored),
        }
