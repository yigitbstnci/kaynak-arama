#!/usr/bin/env python3
"""Validate this fixed data package; never builds or queries a retrieval index."""

import hashlib
import json
from collections import Counter
from pathlib import Path, PurePosixPath
import shutil
import sys
import tempfile


ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_file(path):
    return json.loads(path.read_text(encoding="utf-8"))


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def relative(root, value):
    require(nonempty(value), "Boş yol")
    path = PurePosixPath(value)
    require(not path.is_absolute() and ".." not in path.parts and "\\" not in value,
            f"Güvensiz göreli yol: {value}")
    require(str(path) == value and value != ".", f"Kanonik olmayan yol: {value}")
    target = root / value
    require(not any(root.joinpath(*path.parts[:i]).is_symlink()
                    for i in range(1, len(path.parts) + 1)),
            f"Sembolik bağ desteklenmiyor: {value}")
    return target


def document(path):
    text = path.read_bytes().decode("utf-8")
    require("\r" not in text, f"LF satır sonu gerekli: {path}")
    require(path.suffix in {".md", ".txt"}, f"Desteklenmeyen uzantı: {path}")
    require(text.startswith("---\n"), f"Metaveri başlangıcı yok: {path}")
    header, separator, body = text[4:].partition("\n---\n")
    require(separator and body.strip(), f"Metaveri sonu/gövde yok: {path}")
    meta = json.loads(header)
    require(isinstance(meta, dict), f"Metaveri nesne olmalı: {path}")
    require({"title", "summary"} <= meta.keys() <= {"title", "summary", "tags"},
            f"Metaveri alanları geçersiz: {path}")
    for key, limit in (("title", 160), ("summary", 400)):
        require(nonempty(meta[key]) and len(meta[key]) <= limit,
                f"Boş/uzun {key}: {path}")
    tags = meta.get("tags", [])
    require(isinstance(tags, list) and len(tags) <= 8,
            f"Etiket listesi geçersiz: {path}")
    require(all(nonempty(t) and len(t) <= 60 for t in tags), f"Geçersiz etiket: {path}")
    require(len(tags) == len(set(tags)), f"Tekrarlanan etiket: {path}")
    return meta, body


def snapshot(directory, mapping):
    require(len({v["path"] for v in mapping.values()}) == len(mapping),
            "Anlık durumda yinelenen yol")
    files = {p.relative_to(directory).as_posix() for p in directory.rglob("*") if p.is_file()}
    require(files == {v["path"] for v in mapping.values()}, "Dosya/yol durumu eşleşmiyor")
    for id_, item in mapping.items():
        path = relative(directory, item["path"])
        document(path)
        require(sha(path) == item["sha256"], f"Anlık durum özeti farklı: {id_}")


def check_updates(manifest):
    scenarios = ROOT / "scenarios"
    spec = json_file(scenarios / "steps.json")
    require(spec["schema_version"] == 1 and spec["collection_id"] == manifest["collection_id"]
            and spec["base_version"] == manifest["collection_version"], "Senaryo sürümü farklı")
    state = {d["id"]: {k: d[k] for k in ("path", "sha256")} for d in manifest["documents"]}
    require(spec["base_documents"] == state, "Senaryo başlangıcı manifestle farklı")
    operations = [s["operation"] for s in spec["steps"]]
    require(operations == ["add", "replace_body", "replace_metadata", "delete", "rename"],
            "Beklenen beş güncelleme adımı yok")
    with tempfile.TemporaryDirectory(prefix="nlp-veri-dogrula-") as temp:
        directory = Path(temp) / "corpus"
        shutil.copytree(ROOT / manifest["corpus_root"], directory)
        snapshot(directory, state)
        for number, step in enumerate(spec["steps"], 1):
            require(step["id"] == f"S{number:02}" and nonempty(step["expectation"]),
                    "Adım kimliği/açıklaması geçersiz")
            id_, operation = step["document_id"], step["operation"]
            target = relative(directory, step["path"])
            if operation == "add":
                require(id_ not in state and not target.exists(), "Ekleme mevcut kaydı eziyor")
                added = step["document"]
                require(added["id"] == id_ and added["path"] == step["path"]
                        and added["source"]["kind"] == "generated_original"
                        and nonempty(added["usage"]), "Ek belge kaydı geçersiz")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(relative(scenarios, step["fixture"]), target)
                require(sha(target) == added["sha256"], "Ek belge özeti farklı")
                state[id_] = {"path": step["path"], "sha256": sha(target)}
            else:
                require(id_ in state, f"Bilinmeyen güncelleme kimliği: {id_}")
                old = relative(directory, state[id_]["path"])
                if operation == "rename":
                    require(step["from_path"] == state[id_]["path"] and not target.exists(),
                            "Yeniden adlandırma kaynağı/hedefi geçersiz")
                    target.parent.mkdir(parents=True, exist_ok=True)
                    old.rename(target)
                    state[id_]["path"] = step["path"]
                else:
                    require(target == old, "Adım yolu mevcut eşlemeyle farklı")
                    if operation == "delete":
                        old.unlink()
                        del state[id_]
                    else:
                        fixture = relative(scenarios, step["fixture"])
                        old_meta, old_body = document(old)
                        new_meta, new_body = document(fixture)
                        if operation == "replace_body":
                            require(old_meta == new_meta and old_body != new_body
                                    and old.read_bytes().split(b"\n---\n", 1)[0]
                                    == fixture.read_bytes().split(b"\n---\n", 1)[0],
                                    "İçerik adımı metaveriyi değiştirmiş/gövde aynı")
                            require("her cuma saat 18.00" not in new_body
                                    and "her perşembe saat 17.30" in new_body,
                                    "Yedek zamanı beklenen şekilde değişmemiş")
                        else:
                            require(old_meta != new_meta and old_body == new_body,
                                    "Metaveri adımı gövdeyi değiştirmiş/metaveri aynı")
                        shutil.copyfile(fixture, old)
                        state[id_]["sha256"] = sha(old)
            require(state == step["expected"], f"Beklenen kimlik/yol/özet eşlemesi farklı: {step['id']}")
            snapshot(directory, state)
    return len(spec["steps"])


def main():
    manifest = json_file(ROOT / "manifest.json")
    queries = json_file(ROOT / "queries.json")
    require(manifest["schema_version"] == queries["schema_version"] == 1, "Şema sürümü farklı")
    require(manifest["collection_id"] == queries["collection_id"] == "bellek-gelistirme-v1"
            and manifest["collection_version"] == queries["collection_version"] == "1.0.0",
            "Koleksiyon kimliği/sürümü farklı")
    require(manifest["corpus_root"] == "corpus" and queries["split"] == "development",
            "Kök dizin veya veri bölümü farklı")
    docs = manifest["documents"]
    by_id = {d["id"]: d for d in docs}
    require(len(docs) >= 12 and len(docs) == len(by_id), "Belge sayısı/kimlikleri geçersiz")
    require(all(d["id"] == f"D{i:03}" for i, d in enumerate(docs, 1)), "Belge kimlikleri farklı")
    bodies, formats, features = {}, set(), set()
    for d in docs:
        require(d["language"] in {"tr", "en", "mul"}, f"Geçersiz belge dili: {d['id']}")
        require(d["source"]["kind"] == "generated_original"
                and nonempty(d["source"]["description"]) and nonempty(d["usage"]),
                f"Kaynak/kullanım kaydı eksik: {d['id']}")
        path = relative(ROOT / "corpus", d["path"])
        _, bodies[d["id"]] = document(path)
        require(sha(path) == d["sha256"], f"Belge özeti farklı: {d['id']}")
        formats.add((d["language"], path.suffix))
        features.update(d["features"])
    require({("tr", ".md"), ("tr", ".txt"), ("en", ".md"), ("en", ".txt")} <= formats,
            "TR/EN × md/txt kapsamı eksik")
    require({"mixed", "long_tail", "distractor", "contradiction"} <= features, "Özel örnekler eksik")
    snapshot(ROOT / "corpus", {d["id"]: {k: d[k] for k in ("path", "sha256")} for d in docs})
    counts, unanswered, seen, intents = Counter(), Counter(), set(), {}
    multiple = 0
    for q in queries["queries"]:
        require(q["id"] not in seen and nonempty(q["id"]), "Yinelenen/boş sorgu kimliği")
        seen.add(q["id"])
        require(q["language"] in {"tr", "en"} and nonempty(q["intent_id"])
                and nonempty(q["text"]) and nonempty(q["relevance_criterion"]), "Sorgu alanları eksik")
        relevant = q["relevant_document_ids"]
        require(len(relevant) == len(set(relevant)) and set(relevant) <= by_id.keys(), "Geçersiz etiket")
        require({e["document_id"] for e in q["evidence"]} == set(relevant),
                f"Etiket başına dayanak eksik/fazla: {q['id']}")
        for e in q["evidence"]:
            require(e["language"] in {"tr", "en"} and nonempty(e["quote"])
                    and e["quote"] in bodies[e["document_id"]]
                    and nonempty(e["section"]) and nonempty(e["reason"]),
                    f"Gövde dayanağı geçersiz: {q['id']}")
            require(by_id[e["document_id"]]["language"] in {"mul", e["language"]},
                    f"Dayanak/kaynak dili farklı: {q['id']}")
        directions = sorted({q["language"].upper() + "→" + e["language"].upper() for e in q["evidence"]})
        require(q["directions"] == directions, f"Dil yönü hatalı: {q['id']}")
        require(q["excluded_candidates"], f"Yakın aday açıklaması yok: {q['id']}")
        for excluded in q["excluded_candidates"]:
            require(excluded["document_id"] in by_id and excluded["document_id"] not in relevant
                    and nonempty(excluded["reason"]), f"Geçersiz dışlanan aday: {q['id']}")
        # Translations share relevant documents; their directions naturally differ.
        if q["intent_id"] in intents:
            require(intents[q["intent_id"]] == sorted(relevant), "Aynı niyetin etiketleri farklı")
        intents[q["intent_id"]] = sorted(relevant)
        if not relevant:
            require(not q["evidence"] and not directions and nonempty(q.get("unanswerable_reason")),
                    "Cevapsız sorgu kaydı eksik")
            unanswered[q["language"]] += 1
        else:
            if all(by_id[id_]["language"] != "mul" for id_ in relevant) and len(directions) == 1:
                counts[directions[0]] += 1
            multiple += len(relevant) > 1
    require(all(counts[d] >= 2 for d in ("TR→TR", "EN→EN", "TR→EN", "EN→TR")), "Yön başına iki örnek yok")
    require(unanswered["tr"] >= 1 and unanswered["en"] >= 1 and multiple >= 1, "Cevapsız/çok ilgili kapsamı eksik")
    long_body = bodies["D008"]
    tail_quote = next(q for q in queries["queries"] if q["id"] == "Q009")["evidence"][0]["quote"]
    require(len(long_body.split()) >= 1500 and long_body.index(tail_quote) / len(long_body) >= .85,
            "Uzun gövde/son bölüm koşulu eksik")
    metadata, _ = document(ROOT / "corpus" / by_id["D008"]["path"])
    require(all(term not in json.dumps(metadata) for term in ("Kestrel-C7", "J4", "green")),
            "Son bölüm ayrıntısı metaveriye sızmış")
    steps = check_updates(manifest)
    listed = {}
    for line in (ROOT / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, path = line.split("  ", 1)
        require(path not in listed, "Yinelenen sürüm özeti")
        listed[path] = digest
        require(sha(relative(ROOT, path)) == digest, f"Sürüm özeti farklı: {path}")
    actual = {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*")
              if p.is_file() and p.name != "SHA256SUMS" and "__pycache__" not in p.parts}
    require(actual == listed.keys(), "Sürüm özeti dosya listesi farklı")
    mixed_count = sum(d["language"] == "mul" for d in docs)
    print(f"OK: {len(docs)} UTF-8 belge; TR/EN × md/txt; {mixed_count} karışık dilli belge.")
    print(f"OK: {len(seen)} geliştirme sorgusu; {len(intents)} niyet; tek dilli yön sayıları {dict(sorted(counts.items()))}.")
    print(f"OK: cevapsız TR={unanswered['tr']}, EN={unanswered['en']}; çok ilgili={multiple}; gövde alıntıları doğrulandı.")
    print(f"OK: uzun gövde {len(long_body.split())} sözcük; ayrıntı başlangıcı %{100 * long_body.index(tail_quote) / len(long_body):.1f}.")
    print(f"OK: {steps} güncelleme adımı geçici kopyada doğrulandı; başlangıç corpus değişmedi.")
    print(f"OK: {len(listed)} dosyanın SHA-256 özeti doğrulandı. Anlamsal etiket doğruluğu bu denetimin dışındadır.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f"HATA: {error}", file=sys.stderr)
        sys.exit(1)
