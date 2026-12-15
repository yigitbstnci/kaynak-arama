"""Two-query answer selection with the original abstention decision preserved."""
from copy import deepcopy
from math import log2

from kaynak_arama import service
from kaynak_arama.errors import SourceSearchError
from kaynak_arama.index import published_snapshot_id


class PreserveSearch:
    def __init__(self, engine, translation_dir=None, translator=None):
        self.engine = engine
        self.translation_dir = translation_dir
        self.translator = translator

    def search(self, query, language, *, as_of=None):
        if language not in ("tr", "en"):
            raise SourceSearchError("INVALID_ARGUMENTS", "language must be tr or en.")
        original = self.engine.search(query, as_of=as_of)
        searches = {"original": original}
        selected = None
        # Retaining a rejection also avoids an unnecessary translation/model call.
        if original["best_answer"] is not None:
            if language == "tr":
                if self.translator is None:
                    if not self.translation_dir:
                        raise SourceSearchError("MODEL_NOT_FOUND", "Preserve needs translation_model_dir; see docs/PRESERVE.md.")
                    from .translation import Translator
                    try:
                        self.translator = Translator(self.translation_dir)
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
            current = service.read_source(self.engine.index_dir, selected["source_id"], expected_snapshot_id=snapshot)
            if (current["status"] != "current" or current["current_sha256"] != selected["content_sha256"]
                    or current["text"][selected["start"]:selected["end"]] != selected["text"]):
                raise SourceSearchError("SOURCE_UNREADABLE", "Answer source changed. Update the index and retry.")
        return {"schema_version": "preserve-1", "status": "ok", "query": query,
                "language": language, "as_of": original["as_of"], "snapshot_id": snapshot,
                "best_answer": selected, "original_rejected": original["best_answer"] is None,
                "search_count": len(searches), "searches": searches,
                "semantic_evidence_verified": False}
