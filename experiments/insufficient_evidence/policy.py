"""Cheap, opt-in decisions over an unmodified retrieval response.

Cosine scores are not probabilities. ``insufficient_evidence`` only means this
experimental policy declined the candidates; it does not prove that the archive
has no answer. The lexical guard is deliberately narrow and can miss aliases,
translations, paraphrases, differently ordered names, and lowercase queries.
It can also reject an answer that never spells out the queried full name.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
import math
import re
from types import MappingProxyType
from typing import Iterable, Mapping
import unicodedata


_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_NAME_FORMS = (
    re.compile(r"\s*(?P<name>.+?)\s+kimdir\s*\?\s*", re.IGNORECASE),
    re.compile(r"\s*who\s+(?:is|was)\s+(?P<name>.+?)\s*\?\s*", re.IGNORECASE),
)
# Reject common clauses/titles even when their words are title-cased. This is
# intentionally not a general entity recognizer; ambiguous patterns skip guard.
_GENERIC = frozenset("responsible eligible available required known called named author writer "
                     "president king queen mayor leader person people someone anyone everyone "
                     "nobody somebody something there here the a an for of in on at by to from "
                     "with and or that who which whose this these those his her their our your "
                     "best first last most only new current former next answer winner inventor "
                     "sorumlu sorumlusu proje gorevli baskan yazar kisi kisiler biri kim ve veya icin olan bu "
                     "su en ilk son eski yeni hangi ne nerede nasil".split())


def _tokens(text: str) -> tuple[str, ...]:
    # Fold TR dotted/dotless I together, then remove decomposed accent marks.
    folded = unicodedata.normalize("NFKD", text.casefold().replace("ı", "i"))
    plain = "".join(char for char in folded if not unicodedata.combining(char))
    return tuple(_TOKEN.findall(plain))


@dataclass(frozen=True)
class CorpusEvidence:
    """Reusable lexical inventory of ALL indexed documents, without models/I/O.

    Construction is O(total tokens); queries inspect occurrences of the first
    name token and compare only the small candidate sequence. Document borders
    cannot create names. Accent folding is lexical convenience, not identity
    proof; aliases and cross-language forms need not match.
    """

    documents: tuple[tuple[str, ...], ...]
    positions: Mapping[str, tuple[tuple[int, int], ...]]

    @classmethod
    def from_texts(cls, texts: Iterable[str]) -> "CorpusEvidence":
        if isinstance(texts, str):
            raise ValueError("texts must be an iterable of document strings")
        documents = []
        positions = defaultdict(list)
        for doc_id, text in enumerate(texts):
            if not isinstance(text, str):
                raise ValueError("every document must be a string")
            tokens = _tokens(text)
            documents.append(tokens)
            for offset, token in enumerate(tokens):
                positions[token].append((doc_id, offset))
        return cls(tuple(documents), MappingProxyType(
            {token: tuple(rows) for token, rows in positions.items()}))

    def contains_name(self, name: str) -> bool:
        wanted = _tokens(name)
        if not wanted:
            return False
        return any(self.documents[doc_id][offset:offset + len(wanted)] == wanted
                   for doc_id, offset in self.positions.get(wanted[0], ()))


def extract_name(query: str) -> str | None:
    """Recognize only ``X kimdir?`` / ``Who is/was X?`` with 2–6 name words.

    Each word must begin uppercase and contain letters only, with optional
    internal apostrophe/hyphen. Lowercase/all-generic clauses conservatively
    skip the guard. Capitalization and stopwords cannot prove a human identity;
    aliases, cross-language spellings and paraphrases remain known limitations.
    """
    if not isinstance(query, str):
        return None
    query = unicodedata.normalize("NFC", query)
    for form in _NAME_FORMS:
        match = form.fullmatch(query)
        if match is None:
            continue
        name = match["name"].strip()
        words = name.split()
        if not 2 <= len(words) <= 6:
            return None
        for word in words:
            segments = re.split(r"[-'’]", word)
            if (not word[0].isupper() or any(not segment.isalpha() for segment in segments)
                    or any(token in _GENERIC for token in _tokens(word))):
                return None
        return " ".join(words)
    return None


def apply_policy(response: dict, *, threshold: float, mode: str = "score",
                 corpus: CorpusEvidence | None = None) -> dict:
    """Return an independent JSON body; never mutate raw retrieval evidence.

    ``threshold`` is required and finite, with equality accepted. For ``ok``
    responses, reject if the maximum result score is below threshold; in
    ``score_and_name`` also reject recognized full names absent from corpus.
    Non-ok bodies (including empty archives and errors) retain their semantics.
    Successful results retain every baseline field without policy metadata.
    """
    if (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
            or not math.isfinite(threshold)):
        raise ValueError("threshold must be an explicit finite number")
    if mode not in {"score", "score_and_name"}:
        raise ValueError("mode must be score or score_and_name")
    if mode == "score_and_name" and not isinstance(corpus, CorpusEvidence):
        raise ValueError("score_and_name requires a reusable CorpusEvidence")
    output = deepcopy(response)
    if response.get("status") != "ok":
        return output
    results = response.get("results")
    if not isinstance(results, list) or not results:
        raise ValueError("ok response must contain scored results")
    scores = [result.get("score") for result in results]
    if any(isinstance(score, bool) or not isinstance(score, (int, float))
           or not math.isfinite(score) for score in scores):
        raise ValueError("result scores must be finite numbers")
    reason = None
    if max(scores) < threshold:
        reason = "score_below_threshold"
    elif mode == "score_and_name":
        name = extract_name(response.get("query"))
        if name is not None and not corpus.contains_name(name):
            reason = "name_absent"
    if reason is not None:
        output.update(status="insufficient_evidence", results=[], reason_code=reason,
                      message="Bu deney kuralına göre yeterli kaynak kanıtı bulunamadı.")
    return output
