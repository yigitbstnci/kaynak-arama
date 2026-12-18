"""Inspect Preserve on the packaged demo only. Run with a demo config path."""
import argparse
from importlib import resources
import json
from pathlib import Path

from kaynak_arama.evidence.config import load_config
from kaynak_arama.evidence.preserve import PreserveSearch
from kaynak_arama.evidence.search import E03Search
from kaynak_arama.evidence.translation import Translator

# A reference file is a retrieval target, not a semantic correctness label.
POLICY = "en-offline-access-policy.md"
BACKUP = "en-backup-encryption.md"
RELEASE = "en-release-schedule.md"
DATABASE = "veritabani-karari-2025.md"
CASES = [
    ("polar", POLICY, "Atlas uygulaması çevrimdışı erişimde telemetri gönderiyor mu?"),
    ("polar", POLICY, "Atlas yerel arama sırasında dış sunuculara telemetri gönderir mi?"),
    ("polar", POLICY, "Does Atlas send telemetry during local search?"),
    ("polar", POLICY, "Does Atlas send search queries to external servers during local search?"),
    ("polar", BACKUP, "Günlük yedekler şifreleniyor mu?"),
    ("polar", BACKUP, "Are daily archive backups encrypted?"),
    ("polar", DATABASE, "Atlas projesi 2025 yılında PostgreSQL seçti mi?"),
    ("polar", RELEASE, "Was Atlas 2.0 released in March 2026?"),
    ("span", POLICY, "Atlas hangi verileri dış sunuculara göndermez?"),
    ("span", POLICY, "What does Atlas not send to external servers during local search?"),
    ("span", BACKUP, "Şifreleme anahtarları kaç günde bir değiştiriliyor?"),
    ("span", BACKUP, "How often are encryption keys rotated?"),
    ("span", BACKUP, "Günlük yedekler hangi algoritmayla şifreleniyor?"),
    ("span", RELEASE, "Atlas 2.0 ne zaman yayınlandı?"),
    ("span", RELEASE, "When was Atlas 2.0 released?"),
    ("span", RELEASE, "Atlas 2.0 performans testleri nerede yapıldı?"),
    ("span", DATABASE, "Atlas projesi 2025'te hangi veritabanını seçti?"),
    ("span", DATABASE, "Atlas veritabanı kararının teknik incelemesini kim yürüttü?"),
    ("span", "poyraz-grubu-notu.md", "Poyraz araştırma grubu hangi yıl kuruldu?"),
    ("span", "proje-atlas-ozet.md", "Atlas projesini hangi araştırma grubu yürütüyor?"),
    ("absent", None, "Atlas projesinin yıllık bütçesi kaç liradır?"),
    ("absent", None, "How many employees work at the Ankara laboratory?"),
    ("absent", None, "Atlas bulut sürümünün aylık ücreti nedir?"),
    ("absent", None, "Does Atlas send telemetry during online synchronization?"),
]


def main(path):
    config = load_config(path)
    archive = Path(config["archive_root"])
    examples = resources.files("kaynak_arama").joinpath("examples")
    expected = {p.name: p.read_bytes() for p in examples.iterdir() if p.name.endswith(".md")}
    if any(not (archive / name).is_file() or (archive / name).read_bytes() != raw
           for name, raw in expected.items()):
        raise ValueError("Select a fresh, unmodified packaged demo with --preserve.")
    engine = E03Search(config["index_dir"], config["qa_model_dir"], model_dir=config["e5_model_dir"])
    translator = Translator(config["translation_model_dir"])
    search = PreserveSearch(engine, translator=translator)
    for group, target, query in CASES:
        response = search.search(query, as_of="2026-12-18")
        original = response["searches"]["original"]
        rank = next((r["rank"] for r in original["results"] if r["relative_path"] == target), None)
        best = response["best_answer"]
        # Separate diagnostic only. Never feed this result into Preserve.
        translated = alternative = None
        if response["language"] == "tr" and response["original_rejected"]:
            translated = translator.english(query)
            alternative = engine.search(translated, as_of=response["as_of"])["best_answer"]
        for candidate in (best, alternative):
            if candidate:
                text = expected[candidate["relative_path"]].decode("utf-8")
                assert text[candidate["start"]:candidate["end"]] == candidate["text"]
        print(json.dumps(dict(group=group, query=query, target=target, rank=rank,
                              original=(original["best_answer"] or {}).get("text"),
                              score=max(r["qa"]["score"] for r in original["results"]),
                              translation=translated, alternative=(alternative or {}).get("text"),
                              count=response["search_count"],
                              route=(best or {}).get("route"), source=(best or {}).get("relative_path"),
                              answer=(best or {}).get("text")), ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    main(parser.parse_args().config)
