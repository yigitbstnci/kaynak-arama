#!/usr/bin/env python3
"""Build a local, non-destructive main/e01/e02/e03 entry directory."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def link(path, target):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        if path.resolve() != target.resolve():
            raise ValueError(f"Mevcut bağlantı korunuyor: {path}")
    elif path.exists():
        raise ValueError(f"Mevcut dosya/klasör korunuyor: {path}")
    else:
        path.symlink_to(target, target_is_directory=target.is_dir())


def build(course, checkouts, output, corpora):
    course, output = course.resolve(), output.resolve()
    expected = {"main": "main", "e01": "e01-benzerlik-esigi",
                "e02": "e02-kanit-kontrolu", "e03": "e03-yerel-yanit"}
    for name, checkout in checkouts.items():
        branch = subprocess.check_output(["git", "-C", str(checkout), "branch", "--show-current"], text=True).strip()
        if branch != expected[name]:
            raise ValueError(f"Beklenmeyen dal: {name}: {branch}")
    marker = output / ".kaynak-arama-hub"
    if output.exists() and not marker.exists():
        raise ValueError(f"Mevcut dizin korunuyor; başka --output seçin: {output}")
    output.mkdir(parents=True, exist_ok=True)
    marker.write_text("Local source-search entry directory; targets are preserved in place.\n")
    (output / ".gitignore").write_text("*\n!.gitignore\n!README.md\n")
    entries = []

    def register(name, target, category, *, required=True, temporary=False):
        target = Path(target).absolute()
        exists = target.exists()
        if required and not exists:
            raise ValueError(f"Gerekli kaynak bulunamadı: {target}")
        destination = output / name
        if exists:
            link(destination, target)
        entries.append({"id": name, "path": str(target), "role": category, "required": required,
                        "temporary": temporary, "exists": exists, "hub_link": str(destination) if exists else None,
                        "backup": False})

    for name, checkout in checkouts.items():
        register(name, checkout, "preserved-checkout")
    reports = {"main-sonuclari.md": checkouts["main"] / "docs/NIHAI_SONUCLAR.md",
               "e01-sonuclari.md": checkouts["e01"] / "experiments/insufficient_evidence/RESULTS.md",
               "e02-sonuclari.md": checkouts["e02"] / "experiments/llm_evidence/RESULTS.md",
               "e03-sonuclari.md": checkouts["e03"] / "experiments/decision_model/LOCAL_RESULTS.md",
               "kurulum.md": checkouts["e03"] / "README.md",
               "sunum-haritasi.md": checkouts["e03"] / "docs/SURUMLER_VE_GECMIS.md"}
    for name, target in reports.items():
        register("raporlar/" + name, target, "report")
    for name in ("arastirma", "damitilmis-proje", "ilerleme", "plan", "sunum", "NLP_Projesi_Handoff.md"):
        register("gecmis/" + name, course / name, "previous-work", required=False)
    for name, checkout in checkouts.items():
        register(f"yerel-varliklar/{name}-ham-kayitlar", checkout / "artifacts/local", "raw-evidence")
    for name, target in {"main-kalite": checkouts["main"] / "artifacts/quality",
                         "main-ortam": checkouts["main"] / ".venv",
                         "main-runtime": checkouts["main"] / ".runtime",
                         "main-final-paket": checkouts["main"] / "dist/final",
                         "e03-eski-qa-ortami": checkouts["e03"] / ".runtime/qa-venv",
                         "e03-qa-modeli": checkouts["e03"] / ".models"}.items():
        register("yerel-varliklar/" + name, target, "local-dependency")
    backups = []
    for name, original in corpora.items():
        if not original.is_dir():
            raise ValueError(f"Özgün corpus kayıp; eski freeze yerine yeni veri oluşturulmadı: {original}")
        register("yerel-varliklar/gecici-" + name, original, "original-public-corpus", temporary=True)
        target = output / "yerel-varliklar/kalici-korpusler" / name
        target.mkdir(parents=True, exist_ok=True)
        records = []
        for source in sorted(original.rglob("*")):
            if not source.is_file() or source.is_symlink():
                continue
            relative = source.relative_to(original)
            destination = target / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            expected_hash = digest(source)
            if destination.exists() and digest(destination) != expected_hash:
                raise ValueError(f"Farklı kalıcı corpus kopyası korunuyor: {destination}")
            if not destination.exists():
                shutil.copy2(source, destination)
            if digest(destination) != expected_hash:
                raise ValueError(f"Corpus kopyası doğrulanamadı: {destination}")
            records.append({"file": relative.as_posix(), "bytes": source.stat().st_size, "sha256": expected_hash})
        backups.append({"id": name, "original_root": str(original), "backup_root": str(target),
                        "backup": True, "freeze_archive_root_unchanged": True, "files": records})
    report_files = []
    excluded = {".git", ".venv", ".runtime", ".models", ".codex", ".agents", "__pycache__", "node_modules", "models", "index", "indexes", "venv"}
    roots = [course / "arastirma", course / "damitilmis-proje", course / "ilerleme", course / "plan", course / "sunum"]
    roots += [checkout / "experiments" for checkout in checkouts.values()]
    for root in roots:
        if not root.is_dir():
            continue
        for current, dirs, files in os.walk(root, followlinks=False):
            dirs[:] = [name for name in dirs if name not in excluded and not name.startswith(".")]
            for filename in files:
                source = Path(current) / filename
                if not source.is_symlink() and source.suffix.lower() in {".md", ".pdf", ".docx", ".pptx"}:
                    report_files.append({"path": str(source), "bytes": source.stat().st_size, "sha256": digest(source)})
    manifest = {"created_utc": datetime.now(timezone.utc).isoformat(), "entries": entries,
                "corpus_backups": backups, "preserved_reports": report_files,
                "note": "Links are not backups. Checkouts, freezes, raw/published records and environments were not moved or rewritten."}
    (output / "koruma-manifesti.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not (output / "README.md").exists():
        (output / "README.md").write_text("""# Kaynak Arama çalışma alanı

Başlamak için [güncel sürümün kurulumunu](main/README.md) açın. `main/`, `e01/`, `e02/`,
`e03/` gerçek checkout'lara giden bağlantılardır; dal ve ortamlar taşınmadı.

- [Raporlar](raporlar/) geliştirme aşamalarının sonuçları ve sunum haritasıdır.
- [Geçmiş](gecmis/) önceki araştırma, plan, katkı kayıtları ve sunum dosyalarıdır.
- [Yerel varlıklar](yerel-varliklar/) ham kanıt/model/env alanlarına erişim verir.
- [Koruma manifesti](koruma-manifesti.json) rapor hash'lerini ve doğrulanan public corpus kopyalarını tutar.

Bağlantı yedek değildir. Geçici corpus'ların kalıcı kopyaları
`yerel-varliklar/kalici-korpusler/` altındadır; eski freeze archive_root'ları
bu yeni konumlara çevrilmedi. Bu yerel dizin Git'e gönderilmez.
""", encoding="utf-8")
    return {"output": str(output), "links": len([entry for entry in entries if entry["exists"]]),
            "preserved_reports": len(report_files), "corpus_backup_files": sum(len(item["files"]) for item in backups)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--course-root", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    for name in ("main", "e01", "e02", "e03"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--main-corpus", type=Path, required=True)
    parser.add_argument("--e02-corpus", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.course_root, {name: getattr(args, name).resolve() for name in ("main", "e01", "e02", "e03")},
                           args.output or args.course_root / "kaynak-arama-calisma",
                           {"main-demo": args.main_corpus.resolve(), "e02": args.e02_corpus.resolve()}), ensure_ascii=False))


if __name__ == "__main__":
    main()
