"""Two-query answer selection with the original abstention decision preserved."""
from copy import deepcopy
from math import log2
import re

from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import published_snapshot_id

_TR_CHARS = frozenset("çğıöşüÇĞİÖŞÜ")
_TR_WORDS = frozenset({
    "hangi", "nedir", "kimdir", "neden", "nerede", "nasil", "kac", "ne", "zaman",
    "kim", "icin", "olan", "ve", "ile", "bir", "bu", "gibi", "sonra", "once",
    "olarak", "gore", "kadar", "mi", "mu", "midir", "mudur", "yilinda", "degil",
    "nelerdir", "kacinci", "nereden", "nereye", "kimin", "neyi", "neye",
})
_EN_WORDS = frozenset({
    "what", "which", "who", "where", "when", "why", "how", "is", "are", "was",
    "were", "the", "and", "for", "with", "from", "that", "this", "does", "did",
    "have", "has", "in", "of", "to", "by", "between", "after", "before", "many",
})


def detect_query_language(query: str) -> str:
    """Deterministic, offline TR/EN language heuristic for --language auto."""
    words = re.findall(r"[a-z]+", query.lower())
    tr_hits = sum(word in _TR_WORDS for word in words)
    en_hits = sum(word in _EN_WORDS for word in words)
    # English questions containing Turkish proper nouns (e.g. "What happened in İzmir?")
    # have multiple English function words and zero Turkish ones.
    if en_hits >= 2 and tr_hits == 0:
        return "en"
    if any(ch in _TR_CHARS for ch in query):
        return "tr"
    return "tr" if tr_hits > en_hits else "en"


class PreserveSearch:
    def __init__(self, engine, translation_dir=None, translator=None):
        self.engine = engine
        self.translation_dir = translation_dir
        self.translator = translator
        self._owns_translator = False
        self._catalog_cache = service.CatalogCache()

    def unload(self):
        self._catalog_cache.clear()
        if self.translator is not None and callable(getattr(self.translator, "unload", None)):
            self.translator.unload()
        if self._owns_translator:
            self.translator = None
            self._owns_translator = False

    def search(self, query, language="auto", *, as_of=None):
        if language not in ("tr", "en", "auto"):
            raise SourceSearchError("INVALID_ARGUMENTS", "language must be tr, en, or auto.")
        if not isinstance(query, str) or not query.strip():
            raise SourceSearchError("INVALID_QUERY", "Query must be a non-empty string.")
        resolved_language = detect_query_language(query) if language == "auto" else language
        original = self.engine.search(query, as_of=as_of)
        searches = {"original": original}
        selected = None
        # Retaining a rejection also avoids an unnecessary translation/model call.
        if original["best_answer"] is not None:
            if resolved_language == "tr":
                if self.translator is None:
                    if not self.translation_dir:
                        raise SourceSearchError("MODEL_NOT_FOUND", "Preserve needs translation_model_dir; see docs/PRESERVE.md.")
                    from .translation import Translator
                    try:
                        self.translator = Translator(self.translation_dir)
                        self._owns_translator = True
                    except FileNotFoundError as exc:
                        raise SourceSearchError("MODEL_NOT_FOUND", "Missing translation files. Run setup --preserve --download-models.") from exc
                    except (ImportError, OSError, ValueError, RuntimeError) as exc:
                        raise SourceSearchError("MODEL_LOAD_FAILED", "Could not verify or load translation model.") from exc
                try:
                    translated = self.translator.english(query)
                except (ValueError, RuntimeError, OSError) as exc:
                    raise SourceSearchError("MODEL_LOAD_FAILED", "Translation failed: " + str(exc)) from exc
                if not isinstance(translated, str) or not translated.strip():
                    raise SourceSearchError("INVALID_QUERY", "Translation returned an empty query.")
                searches["english"] = self.engine.search(translated, as_of=original["as_of"])
            for route in ("english", "original"):
                body = searches.get(route)
                if body is None:
                    continue
                accepted = [r for r in body["results"] if r["qa"]["best_span"] is not None]
                if accepted:
                    source = min(accepted, key=lambda r: (
                        -(r["qa"]["score"] - 2 * log2(r["rank"])), r["source_id"],
                        r["qa"]["best_span"]["start"], r["qa"]["best_span"]["end"]))
                    selected = dict(deepcopy(source["qa"]["best_span"]),
                                    route=route, path=source["path"], relative_path=source["relative_path"],
                                    content_sha256=source["content_sha256"], validity=deepcopy(source["validity"]),
                                    score=source["qa"]["score"], rank=source["rank"],
                                    semantic_evidence_verified=False)
                    break
        snapshot = original["snapshot_id"]
        if any(s["snapshot_id"] != snapshot for s in searches.values()) or published_snapshot_id(self.engine.index_dir) != snapshot:
            raise SourceSearchError("SNAPSHOT_CHANGED", "Index changed across preserve queries.", True)
        if selected:
            current = service.read_source(
                self.engine.index_dir, selected["source_id"],
                expected_snapshot_id=snapshot, catalog_cache=self._catalog_cache)
            if (current["status"] != "current" or current["current_sha256"] != selected["content_sha256"]
                    or current["text"][selected["start"]:selected["end"]] != selected["text"]):
                raise SourceSearchError("SOURCE_UNREADABLE", "Answer source changed. Update the index and retry.")
        return {"schema_version": "preserve-1", "status": "ok", "query": query,
                "language": resolved_language, "as_of": original["as_of"], "snapshot_id": snapshot,
                "best_answer": selected, "original_rejected": original["best_answer"] is None,
                "search_count": len(searches), "searches": searches,
                "semantic_evidence_verified": False}
