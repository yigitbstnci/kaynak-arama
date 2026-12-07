#!/usr/bin/env python3
"""Derive deterministic mixed-language labels from the frozen XQuAD fixture.

This command reads source data and emits labels only. It does not copy the
corpus, download models, run retrieval, or certify product acceptance.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import sys
import unicodedata


SCHEMA_VERSION = "mixed-xquad-v1"
SPLITS = {"dev": 40, "selection": 40, "final": 60}
LANGUAGES = {"en", "tr"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(value):
    return hashlib.sha256(value.encode("utf-8") if isinstance(value, str) else value).hexdigest()


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode("utf-8")


def jsonl_bytes(rows):
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True,
                              allow_nan=False) + "\n" for row in rows).encode("utf-8")


def read_json(path):
    return json.loads(path.read_bytes().decode("utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_bytes().decode("utf-8").splitlines()
            if line.strip()]


def source_file(root, relative):
    path = PurePosixPath(relative)
    require(not path.is_absolute() and ".." not in path.parts,
            f"Invalid relative input path: {relative}")
    target = root.joinpath(*path.parts)
    require(target.resolve().is_relative_to(root), f"Input escapes source data: {relative}")
    require(target.is_file(), f"Missing source data: {relative}")
    return target


def verify_input_manifest(root):
    manifest = read_json(source_file(root, "manifest.json"))
    for name, metadata in sorted(manifest["files"].items()):
        payload = source_file(root, name).read_bytes()
        require(sha256(payload) == metadata["sha256"], f"Input hash mismatch: {name}")
        require(len(payload) == metadata["bytes"], f"Input size mismatch: {name}")
    return manifest


def read_raw_questions(root, commit):
    """Verify translated question, paragraph and article identities at source."""
    raw_questions = {}
    for language in sorted(LANGUAGES):
        questions = {}
        raw = read_json(source_file(root, f"raw/xquad/xquad.{language}.json"))
        for article_index, article in enumerate(raw["data"]):
            title = " ".join(unicodedata.normalize("NFKC", article["title"])
                             .replace("_", " ").split()).casefold()
            group_id = "xquad-article-" + sha256(title)[:16]
            for paragraph_index, paragraph in enumerate(article["paragraphs"]):
                question_ids = sorted(question["id"] for question in paragraph["qas"])
                family = "xquad-paragraph-" + sha256(group_id + "|" + "|".join(question_ids))[:20]
                for question in paragraph["qas"]:
                    require(question["id"] not in questions, "Duplicate raw question ID")
                    for answer in question["answers"]:
                        start, text = answer["answer_start"], answer["text"]
                        require(paragraph["context"][start:start + len(text)] == text,
                                "Raw answer annotation does not match its context")
                    questions[question["id"]] = {
                        "group_id": group_id, "paragraph_family_id": family,
                        "document_id": family + "-" + language,
                        "text": question["question"], "context": paragraph["context"],
                        "answers": question["answers"],
                        "pointer": f"/data/{article_index}/paragraphs/{paragraph_index}",
                        "source_url": "https://raw.githubusercontent.com/google-deepmind/xquad/"
                                      f"{commit}/xquad.{language}.json",
                    }
        raw_questions[language] = questions
    require(raw_questions["en"].keys() == raw_questions["tr"].keys(),
            "Raw EN/TR question IDs differ")
    for question_id, english in raw_questions["en"].items():
        turkish = raw_questions["tr"][question_id]
        for field in ("group_id", "paragraph_family_id", "pointer"):
            require(english[field] == turkish[field], f"Nonparallel {field}: {question_id}")
    return raw_questions


def prepare_sources(root, documents):
    sources, by_document, by_group = [], {}, defaultdict(list)
    for document in documents:
        original = PurePosixPath(document["path"])
        require(original.parts[:2] == ("data", "corpus"), "Unexpected document path prefix")
        relative = PurePosixPath(*original.parts[2:]).as_posix()
        require(document["language"] in LANGUAGES, "Unexpected document language")
        payload = source_file(root, "corpus/" + relative).read_bytes()
        require(payload.decode("utf-8") == document["text"],
                f"Document text differs from exact corpus bytes: {document['id']}")
        require(document["id"] not in by_document, "Duplicate document ID")
        row = {
            "source_id": sha256(relative), "relative_path": relative,
            "fixture_path": "corpus/" + relative,
            "original_document_id": document["id"], "group_id": document["group_id"],
            "language": document["language"], "content_sha256": sha256(payload),
            "source_url": document["source_url"],
        }
        sources.append(row)
        by_document[document["id"]] = row
        by_group[document["group_id"]].append(row)
    require(len(sources) == 480 and Counter(row["language"] for row in sources)
            == {"en": 240, "tr": 240}, "Unexpected fixture size or language balance")
    require(len({row["source_id"] for row in sources}) == len(sources),
            "Duplicate source path or source ID")
    return sorted(sources, key=lambda row: row["relative_path"]), by_document, by_group


def validate_query(query, raw_questions, by_document, commit):
    language, target = query["language"], query["target_language"]
    require(language in LANGUAGES and target in LANGUAGES, "Unexpected query language")
    evidence = query["evidence"]
    question_id = evidence["source_question_id"]
    raw = raw_questions[target][question_id]
    require(query["text"] == raw_questions[language][question_id]["text"],
            "Query text differs from its raw source question")
    require(query["group_id"] == raw["group_id"], "Query article family mismatch")
    require(evidence["query_family_id"] == "xquad-question-" + sha256(question_id)[:20],
            "Query family ID mismatch")
    expected = {
        "dataset": "XQuAD", "source_commit": commit, "license": "CC-BY-SA-4.0",
        "paragraph_family_id": raw["paragraph_family_id"],
        "target_json_pointer": raw["pointer"], "target_context_sha256": sha256(raw["context"]),
        "target_source_url": raw["source_url"], "target_answer_annotations": raw["answers"],
    }
    for field, value in expected.items():
        require(evidence[field] == value, f"Query evidence mismatch: {field}")
    source = by_document[raw["document_id"]]
    require(source["group_id"] == raw["group_id"] and source["language"] == target,
            "Source map does not match query evidence")
    require(source["content_sha256"] == sha256(raw["context"] + "\n"),
            "Source file differs from raw context plus the documented terminal LF")
    require(type(query["answerable"]) is bool, "answerable must be boolean")
    if query["answerable"]:
        require(query["relevant_ids"] == [raw["document_id"]]
                and query["exclude_group_ids"] == [], "Positive source label mismatch")
    else:
        require(query["relevant_ids"] == []
                and query["exclude_group_ids"] == [raw["group_id"]]
                and evidence["removed_gold_ids"] == [raw["document_id"]],
                "Controlled removal label mismatch")


def merge_queries(queries, split, answerable, by_document, by_group):
    grouped = defaultdict(list)
    for query in queries:
        if query["answerable"] == answerable:
            grouped[(query["language"], query["text"])].append(query)
    output = []
    for (language, text), origins in sorted(grouped.items()):
        require(len(origins) == 2 and {q["target_language"] for q in origins} == LANGUAGES,
                "Expected exactly two target-language records per unique query")
        first = origins[0]
        for query in origins[1:]:
            for field in ("group_id", "kind"):
                require(query[field] == first[field], f"Merged query {field} mismatch")
            for field in ("source_question_id", "query_family_id", "paragraph_family_id"):
                require(query["evidence"][field] == first["evidence"][field],
                        f"Merged evidence {field} mismatch")
        document_ids = sorted({doc for q in origins for doc in
                               (q["relevant_ids"] if answerable else q["evidence"]["removed_gold_ids"])})
        require(len(document_ids) == 2, "Expected parallel EN/TR source-positive documents")
        relevant = [by_document[doc] for doc in document_ids]
        require({row["language"] for row in relevant} == LANGUAGES,
                "Parallel positive documents are not EN/TR")
        identity = json.dumps([SCHEMA_VERSION, split, language, text, answerable], ensure_ascii=False)
        row = {
            "query_id": "mixed-query-" + sha256(identity), "split": split,
            "text": text, "language": language, "answerable": answerable,
            "kind": "mixed_source_retrieval" if answerable else "controlled_article_family_absence",
            "query_family_id": first["evidence"]["query_family_id"],
            "paragraph_family_id": first["evidence"]["paragraph_family_id"],
            "group_id": first["group_id"],
            "origin_query_ids": sorted(q["id"] for q in origins),
            "origin_target_languages": ["en", "tr"],
            "relevant_document_ids": document_ids if answerable else [],
            "relevant_source_ids": sorted(source["source_id"] for source in relevant) if answerable else [],
            "exclude_group_ids": [] if answerable else [first["group_id"]],
            "evidence_by_target_language": {q["target_language"]: q["evidence"] for q in origins},
        }
        if not answerable:
            removed = by_group[first["group_id"]]
            require({source["language"] for source in removed} == LANGUAGES,
                    "Controlled removal must exclude the article in both languages")
            row.update({"removed_positive_document_ids": document_ids,
                        "removed_positive_source_ids": sorted(source["source_id"] for source in relevant),
                        "excluded_source_ids": sorted(source["source_id"] for source in removed),
                        "eligible_source_count": len(by_document) - len(removed)})
        output.append(row)
    return sorted(output, key=lambda row: row["query_id"])


def prepare(root, output):
    root, output = root.resolve(strict=True), output.resolve()
    require(not output.is_relative_to(root), "Output must be outside the read-only source data")
    original_manifest = verify_input_manifest(root)
    provenance = read_json(source_file(root, "provenance.json"))
    commit = provenance["upstream_commit"]
    require(provenance["license"] == "CC-BY-SA-4.0", "Unexpected source license")
    documents = read_jsonl(source_file(root, "documents.jsonl"))
    sources, by_document, by_group = prepare_sources(root, documents)
    raw_questions = read_raw_questions(root, commit)
    payloads = {"sources.jsonl": jsonl_bytes(sources)}
    split_counts, split_groups, split_families = {}, {}, {}
    all_origin_ids = set()
    for split, count in SPLITS.items():
        queries = read_jsonl(source_file(root, f"queries-{split}.jsonl"))
        for query in queries:
            require(query["id"] not in all_origin_ids, "Duplicate original query ID")
            all_origin_ids.add(query["id"])
            validate_query(query, raw_questions, by_document, commit)
        positive = merge_queries(queries, split, True, by_document, by_group)
        negative = merge_queries(queries, split, False, by_document, by_group)
        require(len(positive) == count and len(negative) == count,
                f"Unexpected unique query counts in {split}")
        require(Counter(q["language"] for q in positive) == {"en": count // 2, "tr": count // 2},
                f"Unbalanced positive query languages in {split}")
        pairing = lambda rows: {(q["language"], q["text"], q["query_family_id"], q["group_id"])
                                for q in rows}
        require(pairing(positive) == pairing(negative), "Positive/removal queries are not paired")
        split_groups[split] = {q["group_id"] for q in positive}
        split_families[split] = {q["query_family_id"] for q in positive}
        split_counts[split] = {"original_rows": len(queries), "answerable_queries": len(positive),
                               "controlled_absence_queries": len(negative),
                               "query_families": len(split_families[split]),
                               "article_families": len(split_groups[split]),
                               "answerable_by_language": dict(Counter(q["language"] for q in positive))}
        payloads[f"queries-{split}.jsonl"] = jsonl_bytes(positive)
        payloads[f"controlled-absence-{split}.jsonl"] = jsonl_bytes(negative)
    for left in SPLITS:
        for right in SPLITS:
            if left < right:
                require(not split_groups[left] & split_groups[right], "Article families overlap splits")
                require(not split_families[left] & split_families[right], "Question families overlap splits")
    input_names = ["manifest.json", "documents.jsonl", "provenance.json", "corpus_license.txt",
                   "raw/xquad/source-manifest.json", "raw/xquad/LICENSE", "raw/xquad/CC-BY-SA4.0.txt",
                   "raw/xquad/xquad.en.json", "raw/xquad/xquad.tr.json"]
    input_names += [f"queries-{split}.jsonl" for split in SPLITS]
    manifest = {
        "schema_version": SCHEMA_VERSION, "status": "labels_prepared_product_not_evaluated",
        "generator_sha256": sha256(Path(__file__).read_bytes()),
        "upstream_commit": commit, "license": provenance["license"],
        "provenance_references": ["provenance.json", "corpus_license.txt", "raw/xquad/source-manifest.json",
                                  "raw/xquad/LICENSE", "raw/xquad/CC-BY-SA4.0.txt"],
        "input_files": {name: {"sha256": sha256(source_file(root, name).read_bytes()),
                               "bytes": source_file(root, name).stat().st_size}
                        for name in sorted(input_names)},
        "output_files": {name: {"sha256": sha256(payload), "bytes": len(payload)}
                         for name, payload in sorted(payloads.items())},
        "verified_original_manifest_files": len(original_manifest["files"]),
        "sources": {"total": len(sources), "by_language": dict(Counter(row["language"] for row in sources))},
        "splits": split_counts,
        "source_id_policy": "SHA256 of UTF-8 encoded POSIX path relative to the corpus root; no prefix",
        "candidate_policy": "All 480 EN/TR sources; controlled absence removes the whole article family in both languages",
        "deduplication_key": ["split", "answerable", "language", "text"],
        "quality_gate": {"metric": "Hit@5 over unique answerable queries and distinct source files",
                         "split": "final", "threshold": 0.9, "minimum_hits": 54, "denominator": 60,
                         "result": None},
        "checks": {"input_manifest_hashes": True, "exact_source_bytes": True,
                   "raw_answer_spans": True, "parallel_EN_TR_source_evidence": True,
                   "split_article_and_question_disjointness": True,
                   "original_target_language_pairs_preserved": True,
                   "controlled_removal_covers_both_languages": True},
        "limitations": ["Existing final queries and outcomes were previously seen; this is not a new independent or blind test.",
                        "XQuAD public QA paragraphs are not a personal archive.",
                        "Known positive translations are labelled; other sources remain unjudged.",
                        "Controlled article removal does not prove natural semantic unanswerability.",
                        "EN/TR translations share question families and are not independent intents.",
                        "No retrieval, model inference, performance measurement or product acceptance run was performed."],
    }
    payloads["manifest.json"] = json_bytes(manifest)
    output.mkdir(parents=True, exist_ok=True)
    for name, payload in sorted(payloads.items()):
        (output / name).write_bytes(payload)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-data", type=Path, required=True,
                        help="Frozen research data directory containing documents.jsonl and corpus/")
    parser.add_argument("--output", type=Path, required=True,
                        help="Destination directory for labels and the deterministic manifest")
    args = parser.parse_args()
    try:
        manifest = prepare(args.source_data, args.output)
    except (ValueError, KeyError, OSError, TypeError) as error:
        print(f"Evaluation preparation failed: {error}", file=sys.stderr)
        return 2
    print(json.dumps({"status": manifest["status"], "sources": manifest["sources"],
                      "splits": manifest["splits"]}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
