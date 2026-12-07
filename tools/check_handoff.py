#!/usr/bin/env python3
"""Check preparation artifacts only; this is not a product acceptance run."""
from __future__ import annotations

from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SPLITS = {"dev": 40, "selection": 40, "final": 60}
SCHEMAS = {
    "search_sources.input", "search_sources.output",
    "read_source.input", "read_source.output", "error",
}


class CheckFailure(Exception):
    """A preparation artifact does not satisfy its recorded contract."""


def require(condition, message):
    if not condition:
        raise CheckFailure(message)


def digest(payload):
    return hashlib.sha256(payload).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def file_under(base, relative):
    relative_path = PurePosixPath(relative)
    require(not relative_path.is_absolute() and ".." not in relative_path.parts,
            f"Manifestte geçersiz göreli yol: {relative}")
    path = base.joinpath(*relative_path.parts).resolve()
    require(path.is_relative_to(base.resolve()) and path.is_file(),
            f"Dosya eksik veya kayıtlı kökün dışında: {relative}")
    return path


def verify_record(base, relative, record):
    payload = file_under(base, relative).read_bytes()
    require(digest(payload) == record["sha256"], f"SHA256 uyuşmazlığı: {relative}")
    if "bytes" in record:
        require(len(payload) == record["bytes"], f"Dosya boyutu uyuşmazlığı: {relative}")


def check_links():
    documents = [ROOT / "README.md", ROOT / "AGENTS.md"]
    documents.extend((ROOT / "docs").rglob("*.md"))
    documents.extend((ROOT / "schemas").rglob("*.md"))
    documents.append(ROOT / "evaluation/README.md")
    broken = []
    for document in documents:
        text = document.read_text(encoding="utf-8")
        # Code examples are not navigable Markdown links.
        text = re.sub(r"(?ms)^\s*(```|~~~).*?^\s*\1\s*$", "", text)
        for raw in re.findall(r"\]\(([^)]+)\)", text):
            target = raw.strip()
            if not target:
                continue
            if target.startswith("<") and ">" in target:
                target = target[1:target.index(">")]
            else:
                target = target.split(maxsplit=1)[0]
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            path = document.parent / unquote(parsed.path)
            if not path.exists():
                broken.append(f"{document.relative_to(ROOT)} → {raw}")
    require(not broken, "Kırık yerel belge bağlantıları: " + "; ".join(broken))
    return f"{len(documents)} belge/rehberin yerel bağlantıları"


def check_schemas():
    try:
        from jsonschema import Draft202012Validator
    except ImportError as exc:
        raise CheckFailure("Hazırlık CI bağımlılığı eksik: jsonschema kurulmalı.") from exc
    folder = ROOT / "schemas"
    actual = {p.name.removesuffix(".schema.json") for p in folder.glob("*.schema.json")}
    require(actual == SCHEMAS, "Beklenen beş JSON şeması bulunamadı.")
    examples = {p.stem for p in (folder / "examples").glob("*.json")}
    require(examples == SCHEMAS, "Beklenen beş şema örneği bulunamadı.")
    for name in sorted(SCHEMAS):
        schema = read_json(folder / f"{name}.schema.json")
        require(schema.get("$schema") == "https://json-schema.org/draft/2020-12/schema",
                f"Yanlış JSON Schema sürümü: {name}")
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(read_json(folder / "examples" / f"{name}.json"))
    return "5 şema ve 5 örnek, JSON Schema Draft 2020-12"


def check_manifests():
    data = ROOT / "fixtures/xquad"
    original = read_json(data / "manifest.json")
    require(len(original["files"]) == 495, "XQuAD manifesti 495 dosya içermeli.")
    for name, record in original["files"].items():
        verify_record(data, name, record)

    evaluation = ROOT / "evaluation"
    manifest = read_json(evaluation / "manifest.json")
    expected_outputs = {"sources.jsonl"}
    expected_outputs.update(f"{prefix}-{split}.jsonl" for split in SPLITS
                            for prefix in ("queries", "controlled-absence"))
    require(set(manifest["output_files"]) == expected_outputs,
            "Etiket manifestinde beklenen yedi veri çıktısı bulunamadı.")
    for name, record in manifest["input_files"].items():
        verify_record(data, name, record)
    for name, record in manifest["output_files"].items():
        verify_record(evaluation, name, record)
    require(manifest["generator_sha256"] == digest((ROOT / "tools/prepare_evaluation.py").read_bytes()),
            "Etiket üreticisinin SHA256 değeri manifestle uyuşmuyor.")

    # The eighth generated file is the manifest itself, which cannot hash itself.
    # Check only its frozen import record; mutable project documents are excluded.
    imports = read_json(ROOT / "provenance/import-manifest.json")["imported_files"]
    records = [r for r in imports if r["destination"] == "evaluation/manifest.json"]
    require(len(records) == 1, "Etiket manifestinin tekil aktarım kaydı bulunamadı.")
    expected = records[0].get("destination_sha256_at_import", records[0]["sha256"])
    require(digest((evaluation / "manifest.json").read_bytes()) == expected,
            "Dondurulmuş etiket manifestinin SHA256 değeri aktarım kaydıyla uyuşmuyor.")
    gate = manifest["quality_gate"]
    require(gate["denominator"] == 60 and gate["minimum_hits"] == 54
            and gate["threshold"] == 0.9 and gate["result"] is None,
            "Hazırlık paketi 54/60 hedefini korumalı ve ürün sonucu içermemeli.")
    return "495 fixture dosyası ve etiket paketinin 8 üretilmiş dosyası"


def check_mapping():
    data = ROOT / "fixtures/xquad"
    evaluation = ROOT / "evaluation"
    sources = read_jsonl(evaluation / "sources.jsonl")
    by_document = {r["original_document_id"]: r for r in sources}
    by_source = {r["source_id"]: r for r in sources}
    require(len(sources) == len(by_document) == len(by_source) == 480,
            "480 benzersiz belge/kaynak kimliği bekleniyor.")
    require(Counter(r["language"] for r in sources) == {"en": 240, "tr": 240},
            "Kaynak dil dağılımı 240 EN + 240 TR olmalı.")
    for row in sources:
        relative = row["relative_path"]
        require(row["source_id"] == digest(relative.encode("utf-8")),
                f"Kaynak kimliği/yol uyuşmazlığı: {relative}")
        require(row["fixture_path"] == "corpus/" + relative,
                f"Fixture/göreli yol uyuşmazlığı: {relative}")
        payload = file_under(data, row["fixture_path"]).read_bytes()
        require(digest(payload) == row["content_sha256"],
                f"Kaynak içerik hash'i uyuşmuyor: {relative}")

    original_ids = []
    article_families, question_families = [], []
    for split, expected_count in SPLITS.items():
        original = read_jsonl(data / f"queries-{split}.jsonl")
        grouped = defaultdict(list)
        for row in original:
            grouped[(row["answerable"], row["language"], row["text"])].append(row)
        positive = read_jsonl(evaluation / f"queries-{split}.jsonl")
        negative = read_jsonl(evaluation / f"controlled-absence-{split}.jsonl")
        require(len(positive) == len(negative) == expected_count,
                f"Yanlış farklı sorgu sayısı: {split}")
        require(Counter(r["language"] for r in positive)
                == {"en": expected_count // 2, "tr": expected_count // 2},
                f"Yanlış sorgu dil dağılımı: {split}")
        require(len({(r["language"], r["text"]) for r in positive}) == expected_count,
                f"Tekrarlanan cevaplanabilir sorgu: {split}")
        for row in positive + negative:
            answerable = bool(row["relevant_source_ids"])
            key = (answerable, row["language"], row["text"])
            prior = grouped[key]
            require(len(prior) == 2 and set(row["origin_query_ids"]) == {r["id"] for r in prior},
                    f"Özgün hedef dil sorgu eşlemesi hatalı: {row['query_id']}")
            require(row["split"] == split and row["answerable"] == answerable,
                    f"Sorgu bölüm/sınıf eşlemesi hatalı: {row['query_id']}")
            original_ids.extend(row["origin_query_ids"])
            if answerable:
                relevant = {rid for r in prior for rid in r["relevant_ids"]}
                require(len(relevant) == 2 and set(row["relevant_document_ids"]) == relevant,
                        f"EN/TR pozitif belge birleşimi hatalı: {row['query_id']}")
                require(set(row["relevant_source_ids"]) == {by_document[rid]["source_id"] for rid in relevant},
                        f"Pozitif ürün kaynak kimliği eşlemesi hatalı: {row['query_id']}")
            else:
                excluded = {r["source_id"] for r in sources if r["group_id"] in row["exclude_group_ids"]}
                require(set(row["excluded_source_ids"]) == excluded
                        and row["eligible_source_count"] == 480 - len(excluded) == 470,
                        f"İki dilde makale çıkarma eşlemesi hatalı: {row['query_id']}")
        article_families.append({r["group_id"] for r in positive})
        question_families.append({r["query_family_id"] for r in positive})
    require(len(original_ids) == len(set(original_ids)) == 560,
            "560 özgün sorgu kimliği kayıpsız ve tekil korunmalı.")
    for families in (article_families, question_families):
        require(all(not families[i] & families[j] for i in range(3) for j in range(i)),
                "Geliştirme/seçim/final makale veya soru aileleri çakışıyor.")
    return "480 kaynak eşlemesi, 40/40/60 sorgu, 560 özgün kimlik ve ayrık aileler"


def main():
    print("Aşama 4 hazırlık CI kontrolü: yalnız devir belgeleri/şema/veri; ürün kabulü değildir.", flush=True)
    checks = (check_links, check_schemas, check_manifests, check_mapping)
    failures = []
    for check in checks:
        try:
            print("GEÇTİ:", check(), flush=True)
        except Exception as exc:
            failures.append(check.__name__)
            print(f"HATA [{check.__name__}]: {exc}", file=sys.stderr)
    if failures:
        print(f"Hazırlık CI başarısız: {len(failures)} kontrol grubu.", file=sys.stderr)
        return 1
    print("Hazırlık CI geçti. Ürün/model çalıştırılmadı; ürün kabul durumları değişmedi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
