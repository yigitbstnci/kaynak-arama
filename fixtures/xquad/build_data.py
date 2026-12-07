#!/usr/bin/env python3
"""Build and verify the frozen public XQuAD retrieval dataset, without models.

Run from any working directory: python3 /path/to/data/build_data.py
Check existing artifacts: python3 /path/to/data/build_data.py --verify-only
Only aggregate counts, checks and hashes are printed. Final contents stay local.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import unicodedata


DATA = Path(__file__).resolve().parent
ROOT = DATA.parent
RAW = DATA / "raw" / "xquad"
SEED = 4129
COMMIT = "7d30520c717524000f0d9d2f9c10a069acd9d285"
PROTOCOL_SHA = "034aebda3fe496c3a6477658877c2c7c5d09c41f7867f55c772253e087eae5ce"
PLAN_SHA = "08718872f082ed92c85d8ff21a0d6670311aeba81a73f044b49d03ee8040c3de"
EXPECTED_RAW = {
    "xquad.en.json": "e4c57d1c9143aaa1c5d265ba5987a65f4e69528d2a98f29d6e75019b10344f29",
    "xquad.tr.json": "92179a564774b7696100d144c1e10870d0a966b6fccbdd254a65b9d2ab1971cc",
    "README.md": "838793dc603e6820b6bf2d6f5d9f7fbf656384958012265d42a47c93200b12f8",
    "CC-BY-SA4.0.txt": "25ddafc153e4cfdafd70729574ef1b44348e1814709e57680d55347038d3f92c",
}
TARGET_FAMILIES = {"dev": 20, "selection": 20, "final": 30}
FROZEN_QUERY_SHA256 = {
    "queries-dev.jsonl": "4d6b46fad9382dad3b5e20f1c5a3a9df07b8ff323afcd5d7fdb088288749db28",
    "queries-selection.jsonl": "4e98f2ce76e15c1bde60ac87578206d2fa458501201a91e70d7b7f27c9abb0d3",
    "queries-final.jsonl": "bbd9b93524d1966c7f97e74f6871566f770dd579c71e951927bb96ef11f1508c",
    "queries-final-paraphrase.jsonl": "6b7866a83d96cac3c7a167e3a7a4e594f715a216b839e54319d1eccede1d5879",
}
DIRECTIONS = (("en", "en"), ("tr", "tr"), ("en", "tr"), ("tr", "en"))
DOCUMENT_FIELDS = {"id", "path", "text", "language", "source_url", "group_id"}
QUERY_FIELDS = {
    "id", "text", "language", "target_language", "relevant_ids", "answerable",
    "group_id", "kind", "exclude_group_ids", "evidence",
}
PARAPHRASE_FIELDS = QUERY_FIELDS | {"original_query_id", "paraphrase_origin"}
SERIALIZATION_CONTRACT = {
    "version": "1.1-exact-source-file-bytes",
    "corpus_file_bytes": "UTF-8 upstream context followed by one serialized LF; existing corpus files preserved.",
    "documents_text": "Exact UTF-8 decode of the corpus file, including its terminal LF.",
    "annotation_offsets": "Original source character offsets remain valid; only a terminal serialization LF is represented.",
    "query_evidence_context_hash": "SHA256 of original upstream context before the serialization LF; query artifacts are unchanged.",
    "source_file_hash": "SHA256 of documents.text encoded as UTF-8 equals the actual corpus file SHA256.",
}
SERIALIZATION_NOTICE = (
    "\nSerialization correction: corpus file bytes are preserved. documents.text includes the exact UTF-8 file contents,\n"
    "including the existing terminal LF. Original source annotations and every query/probe artifact are unchanged.\n"
)


def digest(value: str | bytes) -> str:
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, values) -> None:
    path.write_text("".join(json.dumps(v, ensure_ascii=False, sort_keys=True) + "\n" for v in values), encoding="utf-8")


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def canonical_title(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).replace("_", " ").split()).casefold()


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    chars = []
    for char in value:
        category = unicodedata.category(char)
        if category.startswith("M"):
            continue
        chars.append(char if category[0] in ("L", "N") else " ")
    return " ".join("".join(chars).split())


def check_source_hashes() -> None:
    assert digest((ROOT / "protocol.json").read_bytes()) == PROTOCOL_SHA, "M0 protocol changed"
    assert digest((ROOT / "analysis" / "data-plan.json").read_bytes()) == PLAN_SHA, "Frozen data plan changed"
    for name, expected in EXPECTED_RAW.items():
        assert digest((RAW / name).read_bytes()) == expected, f"Raw source hash mismatch: {name}"
    assert (RAW / "LICENSE").read_bytes() == (RAW / "CC-BY-SA4.0.txt").read_bytes()


def parse_sources():
    check_source_hashes()
    languages = {}
    source_summary = {}
    for language in ("en", "tr"):
        raw = load_json(RAW / f"xquad.{language}.json")
        questions = {}
        paragraphs = {}
        article_titles = {}
        answer_count = 0
        for article_index, article in enumerate(raw["data"]):
            title = canonical_title(article["title"])
            group_id = "xquad-article-" + digest(title)[:16]
            assert group_id not in article_titles, "Canonical article title collision"
            article_titles[group_id] = title
            for paragraph_index, paragraph in enumerate(article["paragraphs"]):
                question_ids = tuple(sorted(q["id"] for q in paragraph["qas"]))
                assert question_ids, "Empty paragraph question family"
                paragraph_key = (group_id, question_ids)
                assert paragraph_key not in paragraphs
                paragraph_id = "xquad-paragraph-" + digest(group_id + "|" + "|".join(question_ids))[:20]
                doc_id = paragraph_id + "-" + language
                record = {
                    "id": doc_id, "group_id": group_id, "paragraph_family_id": paragraph_id,
                    "question_ids": question_ids, "text": paragraph["context"],
                    "language": language, "article_index": article_index,
                    "paragraph_index": paragraph_index,
                    "source_url": f"https://raw.githubusercontent.com/google-deepmind/xquad/{COMMIT}/xquad.{language}.json",
                }
                paragraphs[paragraph_key] = record
                for question in paragraph["qas"]:
                    qid = question["id"]
                    assert qid not in questions, "Duplicate source question id"
                    assert question["answers"], "Unexpected naturally unanswerable source"
                    for answer in question["answers"]:
                        answer_count += 1
                        start, answer_text = answer["answer_start"], answer["text"]
                        assert record["text"][start:start + len(answer_text)] == answer_text, "Invalid human answer span"
                    questions[qid] = {"question": question, "paragraph": record}
        assert len(article_titles) == 48 and len(paragraphs) == 240 and len(questions) == 1190
        assert len(set(p["text"] for p in paragraphs.values())) == 240
        source_summary[language] = {"article_groups": 48, "paragraphs": 240, "questions": 1190, "answer_spans": answer_count, "invalid_answer_spans": 0}
        languages[language] = {"questions": questions, "paragraphs": paragraphs, "article_titles": article_titles}
    assert languages["en"]["questions"].keys() == languages["tr"]["questions"].keys()
    assert languages["en"]["paragraphs"].keys() == languages["tr"]["paragraphs"].keys()
    assert languages["en"]["article_titles"] == languages["tr"]["article_titles"]
    for qid in languages["en"]["questions"]:
        ep = languages["en"]["questions"][qid]["paragraph"]
        tp = languages["tr"]["questions"][qid]["paragraph"]
        assert ep["group_id"] == tp["group_id"] and ep["paragraph_family_id"] == tp["paragraph_family_id"]
    return languages, source_summary


def assign_splits(languages):
    titles = languages["en"]["article_titles"]
    groups = sorted(titles, key=lambda group: digest(f"{SEED}|xquad|{titles[group]}"))
    cut_dev = math.floor(len(groups) * 0.4)
    cut_selection = cut_dev + math.floor(len(groups) * 0.3)
    return {group: "dev" if i < cut_dev else "selection" if i < cut_selection else "final" for i, group in enumerate(groups)}


def question_is_eligible(qid: str, languages, normalized_contexts) -> bool:
    for target_language in ("en", "tr"):
        entry = languages[target_language]["questions"][qid]
        group_id = entry["paragraph"]["group_id"]
        for answer in entry["question"]["answers"]:
            norm = normalize(answer["text"])
            if not norm:
                return False
            needle = " " + norm + " "
            if any(needle in context for other_group, context in normalized_contexts[target_language] if other_group != group_id):
                return False
    return True


def select_families(languages, group_splits):
    normalized_contexts = {
        language: [(p["group_id"], " " + normalize(p["text"]) + " ") for p in content["paragraphs"].values()]
        for language, content in languages.items()
    }
    eligible = {qid for qid in languages["en"]["questions"] if question_is_eligible(qid, languages, normalized_contexts)}
    by_split_group = {split: defaultdict(list) for split in TARGET_FAMILIES}
    for qid in eligible:
        group = languages["en"]["questions"][qid]["paragraph"]["group_id"]
        by_split_group[group_splits[group]][group].append(qid)
    selected = {}
    availability = {}
    for split, target in TARGET_FAMILIES.items():
        by_group = by_split_group[split]
        availability[split] = {"eligible_question_families": sum(map(len, by_group.values())), "eligible_article_groups": len(by_group)}
        assert availability[split]["eligible_question_families"] >= target, "Insufficient eligible families; do not relax the protocol"
        ordered_groups = sorted(by_group, key=lambda group: digest(f"{SEED}|sampling-group|{group}"))
        for group in ordered_groups:
            by_group[group].sort(key=lambda qid: digest(f"{SEED}|sampling-query|{qid}"))
        chosen = []
        round_index = 0
        while len(chosen) < target:
            for group in ordered_groups:
                if round_index < len(by_group[group]):
                    chosen.append(by_group[group][round_index])
                    if len(chosen) == target:
                        break
            round_index += 1
        selected[split] = chosen
    return selected, availability


def make_query(qid, split, source_language, target_language, kind, languages):
    source = languages[source_language]["questions"][qid]
    target = languages[target_language]["questions"][qid]
    paragraph = target["paragraph"]
    positive = kind == "real_source_retrieval"
    family_id = "xquad-question-" + digest(qid)[:20]
    evidence = {
        "dataset": "XQuAD", "source_commit": COMMIT,
        "source_question_id": qid, "query_family_id": family_id,
        "paragraph_family_id": paragraph["paragraph_family_id"],
        "target_source_url": paragraph["source_url"],
        "target_json_pointer": f"/data/{paragraph['article_index']}/paragraphs/{paragraph['paragraph_index']}",
        "target_context_sha256": digest(paragraph["text"]),
        "target_answer_annotations": target["question"]["answers"],
        "annotation_type": "human_source_qa_and_professional_translation",
        "license": "CC-BY-SA-4.0",
        "relevance_limit": "Annotated source-positive only; other paragraphs are unjudged.",
    }
    if not positive:
        evidence.update({
            "transformation": "query-specific removal of all source-article documents",
            "removed_gold_ids": [paragraph["id"]],
            "negative_label_origin": "controlled_synthetic_source_absence",
            "original_question_text_unchanged": True,
            "outside_source_article_normalized_answer_occurrences": 0,
            "absence_limit": "Lexical answer-span exclusion is not a guarantee of semantic absence.",
        })
    identity = f"{SEED}|{split}|{qid}|{source_language}|{target_language}|{kind}"
    return {
        "id": "xquad-query-" + digest(identity)[:24],
        "text": source["question"]["question"],
        "language": source_language, "target_language": target_language,
        "relevant_ids": [paragraph["id"]] if positive else [],
        "answerable": positive, "group_id": paragraph["group_id"], "kind": kind,
        "exclude_group_ids": [] if positive else [paragraph["group_id"]],
        "evidence": evidence,
    }


def expected_probe_original_ids(final_queries):
    by_group = defaultdict(list)
    for query in final_queries:
        if query["answerable"]:
            by_group[query["group_id"]].append(query)
    groups = sorted(by_group, key=lambda group: digest(f"{SEED}|probe-group|{group}"))
    used_families = set()
    selected = []
    for direction_index, (source, target) in enumerate(DIRECTIONS):
        for j in range(5):
            group = groups[(direction_index * 5 + j) % len(groups)]
            candidates = [q for q in by_group[group] if q["language"] == source and q["target_language"] == target and q["evidence"]["query_family_id"] not in used_families]
            candidates.sort(key=lambda query: digest(f"{SEED}|probe-query|{query['id']}"))
            assert candidates, "Paraphrase sampling cannot satisfy frozen balance"
            query = candidates[0]
            used_families.add(query["evidence"]["query_family_id"])
            selected.append(query["id"])
    assert len(selected) == len(used_families) == 20
    return selected


def make_paraphrase_query(original, entry):
    query = dict(original)
    query["id"] = "xquad-paraphrase-" + digest(f"{SEED}|descriptive-probe|{original['id']}")[:24]
    query["text"] = entry["text"]
    query["original_query_id"] = original["id"]
    query["paraphrase_origin"] = "AI reviewer reformulation"
    query["evidence"] = dict(original["evidence"]) | {
        "query_text_origin": "AI reviewer reformulation",
        "paired_original_query_id": original["id"],
        "same_fact_review": entry["same_fact_review"],
        "reviewed_against_original_and_target_context": True,
        "query_label_limit": "AI-authored reformulation retains original human source-positive mapping; it is not a newly human-labelled query.",
        "probe_use": "Descriptive paired test only; not tuning, candidate selection or a hard gate.",
    }
    return query


def build_paraphrase_probe():
    final_queries = read_jsonl(DATA / "queries-final.jsonl")
    originals = {q["id"]: q for q in final_queries}
    reformulations = load_json(DATA / "paraphrase-reformulations.json")
    entries = reformulations["entries"]
    assert len(entries) == 20
    assert [entry["original_query_id"] for entry in entries] == expected_probe_original_ids(final_queries)
    queries = [make_paraphrase_query(originals[entry["original_query_id"]], entry) for entry in entries]
    write_jsonl(DATA / "queries-final-paraphrase.jsonl", sorted(queries, key=lambda query: query["id"]))


def validate_paraphrase_probe():
    originals = {q["id"]: q for q in read_jsonl(DATA / "queries-final.jsonl")}
    entries = load_json(DATA / "paraphrase-reformulations.json")["entries"]
    assert [entry["original_query_id"] for entry in entries] == expected_probe_original_ids(list(originals.values()))
    entry_by_id = {entry["original_query_id"]: entry for entry in entries}
    queries = read_jsonl(DATA / "queries-final-paraphrase.jsonl")
    assert len(queries) == len(entry_by_id) == 20
    groups = Counter()
    directions = Counter()
    families = set()
    ids = set()
    for query in queries:
        assert set(query) == PARAPHRASE_FIELDS and query["id"] not in ids
        ids.add(query["id"])
        original = originals[query["original_query_id"]]
        entry = entry_by_id[original["id"]]
        assert original["answerable"] is True
        assert query == make_paraphrase_query(original, entry)
        assert normalize(query["text"]) != normalize(original["text"]), "Unchanged probe query"
        assert entry["reviewed_against_original_and_target_context"] is True
        assert query["relevant_ids"] == original["relevant_ids"]
        assert query["exclude_group_ids"] == original["exclude_group_ids"] == []
        groups[query["group_id"]] += 1
        directions[query["language"] + "->" + query["target_language"]] += 1
        families.add(query["evidence"]["query_family_id"])
        for answer in query["evidence"]["target_answer_annotations"]:
            if query["language"] == query["target_language"]:
                assert " " + normalize(answer["text"]) + " " not in " " + normalize(query["text"]) + " ", "Probe directly contains its target answer"
    assert len(families) == 20 and len(groups) == 15 and max(groups.values()) == 2
    assert all(directions[f"{source}->{target}"] == 5 for source, target in DIRECTIONS)
    return {
        "passed": True, "query_count": 20, "unique_question_families": 20,
        "source_article_groups": len(groups), "max_queries_per_article_group": max(groups.values()),
        "per_direction": dict(sorted(directions.items())),
        "paraphrase_origin": "AI reviewer reformulation", "hard_gate": False,
        "gold_mapping_preserved": True, "source_context_review_recorded": True,
    }


def validate(languages, group_splits):
    for filename, expected in FROZEN_QUERY_SHA256.items():
        assert digest((DATA / filename).read_bytes()) == expected, "Frozen query/probe bytes changed"
    documents = read_jsonl(DATA / "documents.jsonl")
    assert len(documents) == 480
    doc_by_id = {doc["id"]: doc for doc in documents}
    assert len(doc_by_id) == 480
    all_paragraphs = {p["id"]: p for language in languages.values() for p in language["paragraphs"].values()}
    for doc in documents:
        assert set(doc) == DOCUMENT_FIELDS
        p = all_paragraphs[doc["id"]]
        assert doc["text"] == p["text"] + "\n" and doc["language"] == p["language"] and doc["group_id"] == p["group_id"]
        assert doc["source_url"] == p["source_url"]
        expected_path = f"data/corpus/{doc['language']}/{doc['id']}.md"
        assert doc["path"] == expected_path
        assert (ROOT / doc["path"]).read_bytes() == doc["text"].encode("utf-8")
    assert len(list((DATA / "corpus").glob("*/*.md"))) == 480
    normalized_contexts = {
        language: [(p["group_id"], " " + normalize(p["text"]) + " ") for p in content["paragraphs"].values()]
        for language, content in languages.items()
    }
    seen_ids = set()
    family_splits = {}
    summary = {}
    for split, target in TARGET_FAMILIES.items():
        queries = read_jsonl(DATA / f"queries-{split}.jsonl")
        assert len(queries) == target * 8
        directions = Counter()
        kinds = Counter()
        families = defaultdict(list)
        groups = set()
        for query in queries:
            assert set(query) == QUERY_FIELDS and query["id"] not in seen_ids
            seen_ids.add(query["id"])
            evidence = query["evidence"]
            qid = evidence["source_question_id"]
            family = evidence["query_family_id"]
            assert family not in family_splits or family_splits[family] == split
            family_splits[family] = split
            assert group_splits[query["group_id"]] == split
            source = languages[query["language"]]["questions"][qid]
            target_entry = languages[query["target_language"]]["questions"][qid]
            p = target_entry["paragraph"]
            assert query["text"] == source["question"]["question"]
            assert query["group_id"] == source["paragraph"]["group_id"] == p["group_id"]
            assert evidence["target_context_sha256"] == digest(p["text"])
            assert evidence["target_answer_annotations"] == target_entry["question"]["answers"]
            assert evidence["target_source_url"] == p["source_url"] and evidence["source_commit"] == COMMIT
            assert evidence["target_json_pointer"] == f"/data/{p['article_index']}/paragraphs/{p['paragraph_index']}"
            assert evidence["paragraph_family_id"] == p["paragraph_family_id"]
            assert query["answerable"] is (query["kind"] == "real_source_retrieval")
            candidate_docs = [doc for doc in documents if doc["language"] == query["target_language"] and doc["group_id"] not in query["exclude_group_ids"]]
            if query["answerable"]:
                assert query["exclude_group_ids"] == [] and query["relevant_ids"] == [p["id"]]
                assert len(candidate_docs) == 240
                assert doc_by_id[query["relevant_ids"][0]]["language"] == query["target_language"]
            else:
                assert query["kind"] == "controlled_synthetic_source_absence"
                assert query["relevant_ids"] == [] and query["exclude_group_ids"] == [p["group_id"]]
                assert evidence["removed_gold_ids"] == [p["id"]]
                assert len(candidate_docs) == 235
                assert all(doc["group_id"] != p["group_id"] for doc in candidate_docs)
                assert question_is_eligible(qid, languages, normalized_contexts)
            direction = query["language"] + "->" + query["target_language"]
            directions[(direction, query["kind"])] += 1
            kinds[query["kind"]] += 1
            families[family].append(query)
            groups.add(query["group_id"])
        assert len(families) == target
        assert kinds["real_source_retrieval"] == target * 4 and kinds["controlled_synthetic_source_absence"] == target * 4
        for source_language, target_language in DIRECTIONS:
            for kind in ("real_source_retrieval", "controlled_synthetic_source_absence"):
                assert directions[(f"{source_language}->{target_language}", kind)] == target
        for family_queries in families.values():
            assert len(family_queries) == 8
            for source_language, target_language in DIRECTIONS:
                pair = [q for q in family_queries if q["language"] == source_language and q["target_language"] == target_language]
                assert len(pair) == 2 and pair[0]["text"] == pair[1]["text"]
                assert {q["answerable"] for q in pair} == {True, False}
        summary[split] = {
            "query_families": len(families), "source_article_groups": len(groups),
            "answerable_queries": kinds["real_source_retrieval"],
            "controlled_absence_queries": kinds["controlled_synthetic_source_absence"],
            "total_queries": len(queries),
            "each_direction_answerable": target, "each_direction_controlled_absence": target,
        }
    assert summary["final"]["source_article_groups"] >= 8
    return {
        "passed": True, "documents": 480, "documents_per_language": {"en": 240, "tr": 240},
        "splits": summary,
        "checks": {
            "raw_source_hashes": True, "M0_protocol_and_plan_hashes": True,
            "human_answer_spans": True, "parallel_question_and_paragraph_alignment": True,
            "source_article_and_question_family_split_disjointness": True,
            "exact_jsonl_schemas": True, "source_evidence_and_markdown_equality": True,
            "target_language_filter_and_whole_article_exclusion": True,
            "controlled_absence_normalized_answer_screen": True,
            "paired_queries_and_direction_balance": True,
            "min_final_article_groups": True,
            "documents_text_utf8_equals_actual_corpus_bytes": True,
            "frozen_core_and_probe_query_hashes": True,
        },
        "descriptive_paraphrase_probe": validate_paraphrase_probe(),
    }


def artifact_hashes():
    return {
        str(path.relative_to(DATA)): {"sha256": digest(path.read_bytes()), "bytes": path.stat().st_size}
        for path in sorted(DATA.rglob("*"))
        if path.is_file() and path.name != "manifest.json" and "__pycache__" not in path.parts
    }


def build(languages, source_summary, group_splits):
    selected, availability = select_families(languages, group_splits)
    documents = []
    for language in ("en", "tr"):
        for p in languages[language]["paragraphs"].values():
            relative_path = f"data/corpus/{language}/{p['id']}.md"
            path = ROOT / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            expected_bytes = (p["text"] + "\n").encode("utf-8")
            if not path.exists() or path.read_bytes() != expected_bytes:
                path.write_bytes(expected_bytes)
            documents.append({field: p[field] for field in ("id", "language", "source_url", "group_id")} | {"path": relative_path, "text": path.read_bytes().decode("utf-8")})
    write_jsonl(DATA / "documents.jsonl", sorted(documents, key=lambda doc: doc["id"]))
    for split, question_ids in selected.items():
        queries = [
            make_query(qid, split, source, target, kind, languages)
            for qid in question_ids for source, target in DIRECTIONS
            for kind in ("real_source_retrieval", "controlled_synthetic_source_absence")
        ]
        write_jsonl(DATA / f"queries-{split}.jsonl", sorted(queries, key=lambda query: query["id"]))
    build_paraphrase_probe()
    (DATA / "corpus_license.txt").write_text(
        "XQuAD EN/TR source-retrieval adaptation\n\n"
        "Source: google-deepmind/xquad, commit " + COMMIT + ".\n"
        "https://github.com/google-deepmind/xquad\n"
        "Authors: Mikel Artetxe, Sebastian Ruder and Dani Yogatama.\n"
        "Reference: On the Cross-lingual Transferability of Monolingual Representations (2019; ACL 2020).\n"
        "https://arxiv.org/abs/1910.11856\n"
        "Underlying SQuAD v1.1: Pranav Rajpurkar, Jian Zhang, Konstantin Lopyrev and Percy Liang (2016); Wikipedia passages and human QA annotations.\n"
        "https://rajpurkar.github.io/SQuAD-explorer/\n\n"
        "License: Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0).\n"
        "https://creativecommons.org/licenses/by-sa/4.0/\n"
        "The complete upstream legal text is retained at raw/xquad/CC-BY-SA4.0.txt and its identical LICENSE alias.\n"
        "Retain attribution, source links, license and transformation notice when sharing this adaptation.\n\n"
        "Changes in this adaptation: original contexts copied without rewriting into paragraph Markdown files;\n"
        "original English and professionally translated Turkish questions paired with their annotated source paragraphs;\n"
        "article-group deterministic splitting; target-language filtering; controlled article-removal negatives.\n"
        "Controlled negative labels are synthetic ablation labels attached to real questions. They are not naturally unanswerable QA.\n"
        "The separate 20-query paraphrase probe is AI reviewer reformulation, not newly human-labelled queries.\n"
        "The answer-span screen does not establish semantic absence. No claim of personal-memory validity,\n"
        "exhaustive relevance judgments or absence from model training data is made.\n"
        "This adapted data is distributed under CC BY-SA 4.0.\n" + SERIALIZATION_NOTICE,
        encoding="utf-8",
    )
    write_json(DATA / "provenance.json", {
        "dataset": "XQuAD EN/TR source-retrieval adaptation", "upstream_repository": "https://github.com/google-deepmind/xquad",
        "upstream_commit": COMMIT, "upstream_counts": source_summary, "license": "CC-BY-SA-4.0",
        "official_paper": "https://arxiv.org/abs/1910.11856", "upstream_license_path": "raw/xquad/CC-BY-SA4.0.txt",
        "protocol_sha256": PROTOCOL_SHA, "data_plan_sha256": PLAN_SHA, "seed": SEED,
        "annotation_origin": "SQuAD v1.1 human question/answer-span annotations plus professional XQuAD translations.",
        "transformation": "Paragraph-source retrieval in four directions, article-family splits, paired query-specific source-article-removal ablations.",
        "core_question_text_changed": False, "paraphrase_question_text_changed": True, "context_text_changed": False,
        "descriptive_paraphrase_probe": "20 AI reviewer reformulations of final positives; five per direction; same original source-positive annotations; used only for a descriptive paired test.",
        "document_path_resolution": "Resolve documents.path against the research run root, the parent of data/.",
        "candidate_rules": "Filter documents by target_language; remove every document whose group_id is in exclude_group_ids.",
        "candidate_counts": {"answerable": 240, "controlled_absence": 235},
        "negative_screen": "NFKC+casefold; remove Unicode marks; map non-letter/non-number characters to whitespace; compare contiguous tokens against all remaining target-language contexts.",
        "limitations": [
            "General public QA-source access, not private personal-memory or lifecycle validity.",
            "Known positive paragraph only; unjudged alternatives are not proven irrelevant.",
            "Controlled source absence is synthetic and lexical screening does not guarantee semantic absence.",
            "Questions, translations and ablation counterparts are correlated; use article-cluster uncertainty.",
            "Public benchmark may have appeared in model training.",
            "Public raw and derived files share a filesystem; final sealing is a workflow boundary, not access isolation.",
        ],
        "serialization_contract": SERIALIZATION_CONTRACT,
    })
    validation = validate(languages, group_splits)
    manifest = {
        "version": "1.0", "protocol_sha256": PROTOCOL_SHA, "data_plan_sha256": PLAN_SHA,
        "seed": SEED, "upstream_commit": COMMIT, "license": "CC-BY-SA-4.0",
        "source_counts": source_summary,
        "split_article_group_counts": dict(Counter(group_splits.values())),
        "eligible_family_counts_before_sampling": availability,
        "document_schema": sorted(DOCUMENT_FIELDS), "query_schema": sorted(QUERY_FIELDS),
        "paraphrase_query_schema": sorted(PARAPHRASE_FIELDS),
        "candidate_path_resolution": "documents.path relative to research run root",
        "validation": validation, "files": artifact_hashes(),
        "serialization_contract": SERIALIZATION_CONTRACT,
    }
    write_json(DATA / "manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    languages, source_summary = parse_sources()
    group_splits = assign_splits(languages)
    if args.verify_only:
        manifest = load_json(DATA / "manifest.json")
        assert manifest["serialization_contract"] == SERIALIZATION_CONTRACT
        assert manifest["files"] == artifact_hashes(), "Artifact hash or inventory mismatch"
        assert manifest["validation"] == validate(languages, group_splits), "Validation summary changed"
    else:
        manifest = build(languages, source_summary, group_splits)
    print(json.dumps({
        "mode": "verify-only" if args.verify_only else "build",
        "validation": manifest["validation"],
        "eligible_family_counts_before_sampling": manifest["eligible_family_counts_before_sampling"],
        "manifest_sha256": digest((DATA / "manifest.json").read_bytes()),
        "artifact_files_hashed": len(manifest["files"]),
        "query_file_hashes": {f"queries-{split}.jsonl": manifest["files"][f"queries-{split}.jsonl"]["sha256"] for split in TARGET_FAMILIES},
        "models_executed_by_this_command": False,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
