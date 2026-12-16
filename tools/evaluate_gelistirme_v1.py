#!/usr/bin/env python3
"""Evaluate kaynak-arama on fixtures/gelistirme-v1 (team development data, not blind validation)."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
TOOLS_DIR = PROJECT_ROOT / "tools"
for p in (str(SRC_DIR), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import analyze_quality  # noqa: E402
from kaynak_arama.encoder import E5Encoder  # noqa: E402
from kaynak_arama.index import read_snapshot  # noqa: E402
from kaynak_arama.service import build_index, search_sources, update_index  # noqa: E402


FIXED_SETTINGS = {"chunk_words": 60, "chunk_overlap": 12, "excerpt_chars": 600}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize_direction(raw_dirs: list[str]) -> str | None:
    if not raw_dirs:
        return None
    mapping = {
        "EN→EN": "en-en",
        "EN→TR": "en-tr",
        "TR→EN": "tr-en",
        "TR→TR": "tr-tr",
    }
    return mapping.get(raw_dirs[0], raw_dirs[0].lower().replace("→", "-"))


def run_scenarios(
    fixture_dir: Path,
    work_corpus: Path,
    index_dir: Path,
    encoder: E5Encoder,
    queries_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    steps_data = json.loads((fixture_dir / "scenarios" / "steps.json").read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []

    for step in steps_data["steps"]:
        sid = step["id"]
        op = step["operation"]
        doc_id = step["document_id"]
        checks: list[str] = []
        passed = True

        try:
            if op == "add":
                src = fixture_dir / "scenarios" / step["fixture"]
                dst = work_corpus / step["path"]
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            elif op in ("replace_body", "replace_metadata"):
                src = fixture_dir / "scenarios" / step["fixture"]
                dst = work_corpus / step["path"]
                shutil.copy2(src, dst)
            elif op == "delete":
                target = work_corpus / step["path"]
                target.unlink()
            elif op == "rename":
                src = work_corpus / step["from_path"]
                dst = work_corpus / step["path"]
                dst.parent.mkdir(parents=True, exist_ok=True)
                src.rename(dst)
            else:
                raise ValueError(f"Unsupported operation: {op}")

            upd = update_index(work_corpus, index_dir, encoder=encoder)
            snap = read_snapshot(index_dir)
            indexed_by_path = {d["relative_path"]: d for d in snap["documents"]}

            expected_docs = step["expected"]
            expected_paths = {v["path"]: v["sha256"] for v in expected_docs.values()}

            if len(indexed_by_path) != len(expected_paths):
                passed = False
                checks.append(f"doc_count mismatch: got {len(indexed_by_path)}, expected {len(expected_paths)}")
            else:
                checks.append(f"doc_count={len(indexed_by_path)} ok")

            missing_or_mismatch = []
            for rel, exp_sha in expected_paths.items():
                doc = indexed_by_path.get(rel)
                if doc is None or doc["content_sha256"] != exp_sha:
                    missing_or_mismatch.append(rel)
            if missing_or_mismatch:
                passed = False
                checks.append(f"hash/path mismatch: {missing_or_mismatch}")
            else:
                checks.append("all indexed paths & sha256 match expected")

            if op == "delete" and step["path"] in indexed_by_path:
                passed = False
                checks.append(f"deleted path still present: {step['path']}")
            if op == "rename":
                if step["from_path"] in indexed_by_path:
                    passed = False
                    checks.append(f"old path still present: {step['from_path']}")
                for qid in ("Q003", "Q004"):
                    resp = search_sources(index_dir, queries_by_id[qid]["text"], encoder=encoder)
                    paths = [r["relative_path"] for r in resp["results"]]
                    if step["path"] in paths:
                        checks.append(f"{qid} rank={paths.index(step['path']) + 1} for new path")
                    else:
                        passed = False
                        checks.append(f"{qid} missed new path {step['path']}")
            if sid == "S02":
                resp = search_sources(index_dir, queries_by_id["Q015"]["text"], encoder=encoder)
                paths = [r["relative_path"] for r in resp["results"]]
                if step["path"] in paths:
                    checks.append(f"Q015 rank={paths.index(step['path']) + 1}")
                else:
                    passed = False
                    checks.append("Q015 missed updated D002")
            if sid == "S03":
                resp = search_sources(index_dir, queries_by_id["Q017"]["text"], encoder=encoder)
                paths = [r["relative_path"] for r in resp["results"]]
                if step["path"] in paths:
                    checks.append(f"Q017 rank={paths.index(step['path']) + 1}")
                else:
                    passed = False
                    checks.append("Q017 missed updated D004")

            results.append({
                "id": sid,
                "operation": op,
                "document_id": doc_id,
                "path": step.get("path"),
                "passed": passed,
                "update_summary": {
                    "documents": upd["documents"],
                    "chunks": upd["chunks"],
                    "encoded_chunks": upd["encoded_chunks"],
                    "reused_chunks": upd["reused_chunks"],
                },
                "checks": checks,
            })
        except Exception as exc:
            results.append({
                "id": sid,
                "operation": op,
                "document_id": doc_id,
                "path": step.get("path"),
                "passed": False,
                "error": str(exc),
                "checks": checks,
            })

    return results


def render_report(payload: dict[str, Any]) -> str:
    lines: list[str] = [
        "# `gelistirme-v1` Alan Dışı Kontrol Sonuçları",
        "",
        "> **Not:** `gelistirme-v1`, ekip tarafından hazırlanmış geliştirme verisidir; bağımsız veya kör doğrulama seti değildir. Bu veri üzerinde eşik veya parametre ayarı yapılmamıştır.",
        "",
        f"- **Tarih (UTC):** `{payload['created_at_utc']}`",
        f"- **Kullanılan sabit zayıflık eşiği (`weak_threshold`):** `{payload['weak_threshold']:.16f}` (`{payload['threshold_source']}`)",
        f"- **Belge / Parça sayısı:** {payload['build']['documents']} belge, {payload['build']['chunks']} parça",
        "",
    ]

    summary = payload["metrics"]
    ov = summary["overall"]
    lines.append("## Cevaplanabilir Sorgular Özeti (n = 15)")
    lines.append("")
    lines.append("| Kapsam | n | Hit@1 | Hit@5 | MRR@5 |")
    lines.append("| --- | ---: | ---: | ---: | ---: |")
    lines.append(
        f"| Genel | {ov['n']} | {ov['hit1_count']}/{ov['n']} ({ov['hit1']:.4f}) "
        f"| {ov['hit5_count']}/{ov['n']} ({ov['hit5']:.4f}) | {ov['mrr5']:.4f} |"
    )
    for d, dm in summary["by_direction"].items():
        lines.append(
            f"| `{d}` | {dm['n']} | {dm['hit1_count']}/{dm['n']} ({dm['hit1']:.4f}) "
            f"| {dm['hit5_count']}/{dm['n']} ({dm['hit5']:.4f}) | {dm['mrr5']:.4f} |"
        )
    lines.append("")

    lines.append("## Cevapsız Sorgular (Sabit Dev-Freeze Eşiği İle)")
    lines.append("")
    lines.append("| Sorgu | Dil | Top-1 Belge | Top-1 Skor | Eşik Altında mı? | `match_status` |")
    lines.append("| --- | --- | --- | ---: | --- | --- |")
    for row in payload["unanswerable_rows"]:
        below = "Evet" if row["below_threshold"] else "Hayır"
        lines.append(
            f"| `{row['query_id']}` | `{row['language']}` | `{row['top_relative_path']}` "
            f"| {row['top_score']:.4f} | {below} | `{row['top_status']}` |"
        )
    lines.append("")

    lines.append("## Sorgu Bazlı Ayrıntı (Cevaplanabilir)")
    lines.append("")
    lines.append("| Sorgu | Yön | İlgili Belge(ler) | İlk İlgili Sıra | Tümü Top-5'te mi? | Top-1 Skor | `match_status` |")
    lines.append("| --- | --- | --- | ---: | --- | ---: | --- |")
    for row in payload["rows"]:
        if not row["answerable"]:
            continue
        rank_str = str(row["first_relevant_rank"]) if row["first_relevant_rank"] is not None else "-"
        all_rel = "Evet" if row["all_relevant_in_top5"] else "Hayır"
        lines.append(
            f"| `{row['query_id']}` | `{row['direction']}` | `{', '.join(row['relevant_paths'])}` "
            f"| {rank_str} | {all_rel} | {row['top_score']:.4f} | `{row['top_status']}` |"
        )
    lines.append("")

    lines.append("## Güncelleme Senaryoları (`scenarios/steps.json` + `update_index`)")
    lines.append("")
    lines.append("| Adım | İşlem | Belge | Durum | Yeniden Kodlanan / Tekrar Kullanılan Parça |")
    lines.append("| --- | --- | --- | --- | --- |")
    for s in payload["scenarios"]:
        st = "GEÇTİ" if s["passed"] else "KALDI"
        u = s.get("update_summary", {})
        enc = f"{u.get('encoded_chunks', '-')} / {u.get('reused_chunks', '-')}"
        lines.append(f"| `{s['id']}` | `{s['operation']}` | `{s['document_id']}` | {st} | {enc} |")
    lines.append("")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-dir", default="fixtures/gelistirme-v1")
    parser.add_argument("--model-dir", default=".runtime/mac-e5-fresh-20261208")
    parser.add_argument("--freeze", default="artifacts/quality/freeze-20261216.json")
    parser.add_argument("--output-dir", default="artifacts/gelistirme-v1/20261216")
    args = parser.parse_args(argv)

    fixture_dir = Path(args.fixture_dir).resolve()
    model_dir = Path(args.model_dir).resolve()
    freeze_path = Path(args.freeze).resolve()
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    freeze_data = json.loads(freeze_path.read_text(encoding="utf-8"))
    weak_threshold = float(freeze_data["settings"]["weak_threshold"])

    manifest = json.loads((fixture_dir / "manifest.json").read_text(encoding="utf-8"))
    doc_id_to_path = {d["id"]: d["path"] for d in manifest["documents"]}
    queries_data = json.loads((fixture_dir / "queries.json").read_text(encoding="utf-8"))
    queries = queries_data["queries"]
    queries_by_id = {q["id"]: q for q in queries}

    encoder = E5Encoder(model_dir=model_dir)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = Path(tmp)
        work_corpus = tmp_root / "corpus"
        index_dir = tmp_root / "index"
        shutil.copytree(fixture_dir / "corpus", work_corpus)

        settings = {**FIXED_SETTINGS, "weak_threshold": weak_threshold}
        build_res = build_index(work_corpus, index_dir, encoder=encoder, settings=settings)

        rows: list[dict[str, Any]] = []
        unanswerable_rows: list[dict[str, Any]] = []

        for q in queries:
            resp = search_sources(index_dir, q["text"], encoder=encoder)
            results = resp["results"]
            rel_ids = q["relevant_document_ids"]
            rel_paths = [doc_id_to_path[did] for did in rel_ids]
            rel_path_set = set(rel_paths)
            answerable = len(rel_paths) > 0
            direction = normalize_direction(q["directions"])

            top1 = results[0] if results else None
            top_score = float(top1["score"]) if top1 else None
            top_status = top1["match_status"] if top1 else None
            top_rel_path = top1["relative_path"] if top1 else None

            first_rank = None
            found_rel = set()
            for r in results:
                if r["relative_path"] in rel_path_set:
                    found_rel.add(r["relative_path"])
                    if first_rank is None:
                        first_rank = int(r["rank"])

            row = {
                "panel": "gelistirme-v1",
                "query_id": q["id"],
                "language": q["language"],
                "direction": direction,
                "answerable": answerable,
                "relevant_document_ids": rel_ids,
                "relevant_paths": rel_paths,
                "first_relevant_rank": first_rank if answerable else None,
                "hit5": (first_rank is not None and first_rank <= 5) if answerable else None,
                "all_relevant_in_top5": (found_rel == rel_path_set) if answerable else None,
                "top_score": top_score,
                "top_status": top_status,
                "top_relative_path": top_rel_path,
                "below_threshold": (top_score < weak_threshold) if top_score is not None else None,
                "results": [
                    {
                        "rank": r["rank"],
                        "relative_path": r["relative_path"],
                        "score": r["score"],
                        "match_status": r["match_status"],
                    }
                    for r in results
                ],
            }
            rows.append(row)
            if not answerable:
                unanswerable_rows.append(row)

        scenarios = run_scenarios(fixture_dir, work_corpus, index_dir, encoder, queries_by_id)

    metrics = analyze_quality.summarize_rows(rows)
    payload = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Team development data (gelistirme-v1), not independent/blind validation. No tuning performed.",
        "weak_threshold": weak_threshold,
        "threshold_source": str(freeze_path.relative_to(PROJECT_ROOT)),
        "build": {
            "documents": build_res["documents"],
            "chunks": build_res["chunks"],
            "encoded_chunks": build_res["encoded_chunks"],
        },
        "metrics": metrics,
        "unanswerable_rows": unanswerable_rows,
        "rows": rows,
        "scenarios": scenarios,
    }

    (output_dir / "results.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (output_dir / "report.md").write_text(render_report(payload), encoding="utf-8")
    print(json.dumps({
        "status": "ok",
        "overall": metrics["overall"],
        "by_direction": metrics["by_direction"],
        "scenarios_passed": sum(1 for s in scenarios if s["passed"]),
        "scenarios_total": len(scenarios),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
