#!/usr/bin/env python3
"""Analyze evaluation rows.jsonl files and compute Hit@1, Hit@5, MRR@5 metrics."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
from typing import Any, Iterable


DIRECTION_ORDER = ("en-en", "en-tr", "tr-en", "tr-tr")


def reciprocal_rank(first_relevant_rank: int | None, k: int = 5) -> float:
    """Return 1 / rank when 1 <= rank <= k, else 0.0."""
    if first_relevant_rank is None or isinstance(first_relevant_rank, bool):
        return 0.0
    if 1 <= first_relevant_rank <= k:
        return 1.0 / float(first_relevant_rank)
    return 0.0


def compute_metrics(rows: Iterable[dict[str, Any]], k: int = 5) -> dict[str, Any]:
    """Compute retrieval metrics over rows, separating answerable vs controlled-absence."""
    row_list = list(rows)
    answerable = [r for r in row_list if r.get("answerable") is True]
    absence = [r for r in row_list if r.get("answerable") is False]

    n = len(answerable)
    absence_n = len(absence)

    hit1_count = 0
    hit5_count = 0
    rr_sum = 0.0

    cross_rows = [r for r in answerable if isinstance(r.get("cross_language_hit5"), bool)]
    same_rows = [r for r in answerable if isinstance(r.get("same_language_hit5"), bool)]

    for r in answerable:
        rank = r.get("first_relevant_rank")
        if rank is not None and not isinstance(rank, bool):
            if rank == 1:
                hit1_count += 1
            if 1 <= rank <= k:
                hit5_count += 1
            rr_sum += reciprocal_rank(rank, k=k)
        elif r.get("hit5") is True:
            hit5_count += 1

    cross_hits = sum(1 for r in cross_rows if r["cross_language_hit5"]) if cross_rows else None
    same_hits = sum(1 for r in same_rows if r["same_language_hit5"]) if same_rows else None

    pos_weak = sum(1 for r in answerable if r.get("top_status") == "weak")
    pos_cand = sum(1 for r in answerable if r.get("top_status") == "candidate")
    abs_weak = sum(1 for r in absence if r.get("top_status") == "weak")
    abs_cand = sum(1 for r in absence if r.get("top_status") == "candidate")

    return {
        "n": n,
        "controlled_absence_n": absence_n,
        "total_rows": len(row_list),
        "hit1_count": hit1_count,
        "hit1": (hit1_count / n) if n > 0 else None,
        "hit5_count": hit5_count,
        "hit5": (hit5_count / n) if n > 0 else None,
        "mrr5": (rr_sum / n) if n > 0 else None,
        "same_language_hit5_count": same_hits,
        "same_language_hit5": (same_hits / len(same_rows)) if same_rows else None,
        "cross_language_hit5_count": cross_hits,
        "cross_language_hit5": (cross_hits / len(cross_rows)) if cross_rows else None,
        "positive_top1_candidate": pos_cand,
        "positive_top1_weak": pos_weak,
        "absence_top1_candidate": abs_cand,
        "absence_top1_weak": abs_weak,
    }


def _sorted_direction_keys(keys: Iterable[str]) -> list[str]:
    key_set = set(keys)
    ordered = [d for d in DIRECTION_ORDER if d in key_set]
    extras = sorted(d for d in key_set if d not in DIRECTION_ORDER)
    return ordered + extras


def summarize_rows(rows: Iterable[dict[str, Any]], k: int = 5) -> dict[str, Any]:
    """Summarize metrics overall, per panel, per query language, and per direction."""
    row_list = list(rows)
    by_panel_raw: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_direction_raw: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for r in row_list:
        panel = r.get("panel") or "unknown"
        by_panel_raw[str(panel)].append(r)
        direction = r.get("direction")
        if isinstance(direction, str) and direction:
            by_direction_raw[direction].append(r)

    panels: dict[str, Any] = {}
    for panel_name in sorted(by_panel_raw.keys()):
        p_rows = by_panel_raw[panel_name]
        lang_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        dir_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in p_rows:
            lang = r.get("language")
            if isinstance(lang, str) and lang:
                lang_groups[lang].append(r)
            direction = r.get("direction")
            if isinstance(direction, str) and direction:
                dir_groups[direction].append(r)

        panels[panel_name] = {
            "overall": compute_metrics(p_rows, k=k),
            "by_query_language": {
                lang: compute_metrics(lang_groups[lang], k=k)
                for lang in sorted(lang_groups.keys())
            },
            "by_direction": {
                d: compute_metrics(dir_groups[d], k=k)
                for d in _sorted_direction_keys(dir_groups.keys())
            },
        }

    by_direction = {
        d: compute_metrics(by_direction_raw[d], k=k)
        for d in _sorted_direction_keys(by_direction_raw.keys())
    }

    return {
        "k": k,
        "overall": compute_metrics(row_list, k=k),
        "panels": panels,
        "by_direction": by_direction,
    }


def _fmt_rate(val: float | None) -> str:
    if val is None:
        return "-"
    return f"{val:.4f}"


def _fmt_count_rate(count: int | None, n: int, rate: float | None) -> str:
    if count is None or rate is None or n == 0:
        return "-"
    return f"{count}/{n} ({rate:.4f})"


def render_markdown(summary: dict[str, Any], title: str = "Kalite Analizi") -> str:
    """Render summary dictionary as Markdown tables."""
    lines: list[str] = [f"# {title}", ""]

    lines.append("## Genel Özet")
    lines.append("")
    lines.append("| Kapsam | Cevaplanabilir (n) | Kontrollü Çıkarma | Hit@1 | Hit@5 | MRR@5 | Çapraz Dil Hit@5 |")
    lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")

    ov = summary["overall"]
    lines.append(
        f"| Toplam | {ov['n']} | {ov['controlled_absence_n']} "
        f"| {_fmt_count_rate(ov['hit1_count'], ov['n'], ov['hit1'])} "
        f"| {_fmt_count_rate(ov['hit5_count'], ov['n'], ov['hit5'])} "
        f"| {_fmt_rate(ov['mrr5'])} "
        f"| {_fmt_count_rate(ov['cross_language_hit5_count'], ov['n'], ov['cross_language_hit5'])} |"
    )
    for panel_name, p_data in summary.get("panels", {}).items():
        pm = p_data["overall"]
        lines.append(
            f"| Panel: `{panel_name}` | {pm['n']} | {pm['controlled_absence_n']} "
            f"| {_fmt_count_rate(pm['hit1_count'], pm['n'], pm['hit1'])} "
            f"| {_fmt_count_rate(pm['hit5_count'], pm['n'], pm['hit5'])} "
            f"| {_fmt_rate(pm['mrr5'])} "
            f"| {_fmt_count_rate(pm['cross_language_hit5_count'], pm['n'], pm['cross_language_hit5'])} |"
        )
    lines.append("")

    for panel_name, p_data in summary.get("panels", {}).items():
        if p_data.get("by_query_language"):
            lines.append(f"## Panel `{panel_name}` — Sorgu Diline Göre")
            lines.append("")
            lines.append("| Sorgu Dili | Cevaplanabilir (n) | Kontrollü Çıkarma | Hit@1 | Hit@5 | MRR@5 | Çapraz Dil Hit@5 |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
            for lang, lm in p_data["by_query_language"].items():
                lines.append(
                    f"| `{lang}` | {lm['n']} | {lm['controlled_absence_n']} "
                    f"| {_fmt_count_rate(lm['hit1_count'], lm['n'], lm['hit1'])} "
                    f"| {_fmt_count_rate(lm['hit5_count'], lm['n'], lm['hit5'])} "
                    f"| {_fmt_rate(lm['mrr5'])} "
                    f"| {_fmt_count_rate(lm['cross_language_hit5_count'], lm['n'], lm['cross_language_hit5'])} |"
                )
            lines.append("")

    by_dir = summary.get("by_direction", {})
    if by_dir:
        lines.append("## Dil Yönlerine Göre")
        lines.append("")
        lines.append("| Yön | Cevaplanabilir (n) | Kontrollü Çıkarma | Hit@1 | Hit@5 | MRR@5 | Çapraz Dil Hit@5 |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for d, dm in by_dir.items():
            lines.append(
                f"| `{d}` | {dm['n']} | {dm['controlled_absence_n']} "
                f"| {_fmt_count_rate(dm['hit1_count'], dm['n'], dm['hit1'])} "
                f"| {_fmt_count_rate(dm['hit5_count'], dm['n'], dm['hit5'])} "
                f"| {_fmt_rate(dm['mrr5'])} "
                f"| {_fmt_count_rate(dm['cross_language_hit5_count'], dm['n'], dm['cross_language_hit5'])} |"
            )
        lines.append("")

    return "\n".join(lines)


def load_rows(inputs: Iterable[str | Path]) -> tuple[list[dict[str, Any]], list[str]]:
    """Load rows from one or more JSONL files or directories containing rows.jsonl."""
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            direct = p / "rows.jsonl"
            if direct.is_file():
                files.append(direct)
            else:
                found = sorted(p.rglob("rows.jsonl"))
                files.extend(found)
        else:
            raise FileNotFoundError(f"Input path not found: {p}")

    if not files:
        raise ValueError("No rows.jsonl files found in inputs")

    rows: list[dict[str, Any]] = []
    loaded_paths: list[str] = []
    for f in files:
        loaded_paths.append(str(f))
        text = f.read_text(encoding="utf-8")
        for line in text.splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows, loaded_paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", help="One or more rows.jsonl files or directories")
    parser.add_argument("--output-json", help="Path to write JSON summary")
    parser.add_argument("--output-md", help="Path to write Markdown report")
    parser.add_argument("--output-dir", help="Directory to write analysis.json and analysis.md")
    parser.add_argument("--title", default="Kalite Analizi", help="Title for Markdown report")
    args = parser.parse_args(argv)

    rows, loaded_paths = load_rows(args.inputs)
    summary = summarize_rows(rows)
    summary["sources"] = loaded_paths
    md_text = render_markdown(summary, title=args.title)

    out_json = Path(args.output_json) if args.output_json else None
    out_md = Path(args.output_md) if args.output_md else None
    if args.output_dir:
        out_dir = Path(args.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        if out_json is None:
            out_json = out_dir / "analysis.json"
        if out_md is None:
            out_md = out_dir / "analysis.md"

    if out_json is not None:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if out_md is not None:
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(md_text, encoding="utf-8")

    if out_json is None and out_md is None:
        print(md_text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
