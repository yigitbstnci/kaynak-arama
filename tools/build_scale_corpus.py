#!/usr/bin/env python3
"""Fetch Wikipedia distractor articles via HuggingFace datasets-server API for scale testing."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import random
import re
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


API_BASE = "https://datasets-server.huggingface.co"
DATASET = "wikimedia/wikipedia"
CONFIGS = {
    "tr": "20231101.tr",
    "en": "20231101.en",
}
USER_AGENT = "kaynak-arama-scale-eval/0.4.0"


def normalize_title(title: str) -> str:
    return re.sub(r"[\s_]+", " ", title.strip()).casefold()


def load_xquad_titles(xquad_raw_dir: Path) -> set[str]:
    titles: set[str] = set()
    for fname in ("xquad.en.json", "xquad.tr.json"):
        path = xquad_raw_dir / fname
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
            for article in data.get("data", []):
                t = article.get("title")
                if isinstance(t, str) and t.strip():
                    titles.add(normalize_title(t))
    return titles


def fetch_json(url: str, timeout: float = 30.0, max_retries: int = 6) -> dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(max_retries):
        req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        try:
            with urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504):
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                if retry_after:
                    try:
                        wait = max(float(retry_after), 5.0)
                    except ValueError:
                        wait = min(15.0 * (attempt + 1), 90.0)
                else:
                    wait = min(15.0 * (attempt + 1), 90.0)
                print(f"HTTP {exc.code} (Retry-After={retry_after}); sleeping {wait:.1f}s (attempt {attempt + 1}/{max_retries})", flush=True)
                time.sleep(wait)
                continue
            raise
        except URLError as exc:
            last_err = exc
            time.sleep(min(2.0 ** attempt, 16.0))
    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts: {last_err}")


def get_split_num_rows(config: str) -> int:
    url = f"{API_BASE}/size?dataset={quote(DATASET, safe='')}&config={quote(config, safe='')}"
    data = fetch_json(url)
    splits = data.get("size", {}).get("splits", [])
    for sp in splits:
        if sp.get("split") == "train":
            return int(sp["num_rows"])
    raise RuntimeError(f"Could not find train split size for {config}: {data}")


def truncate_to_words_paragraph(text: str, min_words: int = 80, max_words: int = 300) -> tuple[str, int] | None:
    raw_words = text.split()
    if len(raw_words) < min_words:
        return None

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text.strip()) if p.strip()]
    if not paragraphs:
        paragraphs = [p.strip() for p in text.splitlines() if p.strip()]

    kept: list[str] = []
    word_total = 0
    for para in paragraphs:
        p_words = para.split()
        if not p_words:
            continue
        if word_total + len(p_words) <= max_words:
            kept.append(para)
            word_total += len(p_words)
        else:
            if word_total >= min_words:
                break
            remaining = max_words - word_total
            kept.append(" ".join(p_words[:remaining]))
            word_total += remaining
            break

    if word_total < min_words:
        return None
    result = "\n\n".join(kept).strip()
    return result, word_total


def fetch_language_articles(
    lang: str,
    config: str,
    target_count: int,
    seed: int,
    excluded_titles: set[str],
    min_words: int,
    max_words: int,
    batch_size: int = 100,
    delay: float = 1.2,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    num_rows = get_split_num_rows(config)
    rng = random.Random(seed)
    max_block = max(1, (num_rows - batch_size) // batch_size)
    tried_blocks: set[int] = set()
    seen_titles: set[str] = set()
    seen_row_ids: set[int] = set()

    articles: list[dict[str, Any]] = []
    requests_made = 0
    dropped_short = 0
    dropped_xquad = 0
    dropped_dup = 0

    while len(articles) < target_count:
        if len(tried_blocks) >= max_block:
            raise RuntimeError(f"Exhausted blocks for {lang} before reaching {target_count} (got {len(articles)})")
        block = rng.randrange(0, max_block)
        if block in tried_blocks:
            continue
        tried_blocks.add(block)
        offset = block * batch_size

        url = (
            f"{API_BASE}/rows?dataset={quote(DATASET, safe='')}"
            f"&config={quote(config, safe='')}&split=train&offset={offset}&length={batch_size}"
        )
        data = fetch_json(url)
        requests_made += 1

        for item in data.get("rows", []):
            if len(articles) >= target_count:
                break
            row_idx = int(item["row_idx"])
            row = item.get("row", {})
            title = str(row.get("title", "")).strip()
            text = str(row.get("text", "")).strip()
            wiki_id = str(row.get("id", ""))
            if not title or not text:
                dropped_short += 1
                continue
            norm_t = normalize_title(title)
            if norm_t in excluded_titles:
                dropped_xquad += 1
                continue
            if row_idx in seen_row_ids or norm_t in seen_titles:
                dropped_dup += 1
                continue
            truncated = truncate_to_words_paragraph(text, min_words=min_words, max_words=max_words)
            if truncated is None:
                dropped_short += 1
                continue
            body, word_count = truncated
            seen_row_ids.add(row_idx)
            seen_titles.add(norm_t)
            articles.append({
                "lang": lang,
                "config": config,
                "row_idx": row_idx,
                "wiki_id": wiki_id,
                "title": title,
                "word_count": word_count,
                "body": body,
            })

        if requests_made % 5 == 0 or len(articles) >= target_count:
            print(f"[{lang}] req={requests_made}, kept={len(articles)}/{target_count}", flush=True)
        time.sleep(delay)

    stats = {
        "config": config,
        "split": "train",
        "total_split_rows": num_rows,
        "requests_made": requests_made,
        "kept": len(articles),
        "dropped_short": dropped_short,
        "dropped_xquad_title": dropped_xquad,
        "dropped_duplicate": dropped_dup,
    }
    return articles, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--per-lang", type=int, default=2500)
    parser.add_argument("--seed", type=int, default=20261216)
    parser.add_argument("--min-words", type=int, default=80)
    parser.add_argument("--max-words", type=int, default=300)
    parser.add_argument("--xquad-raw-dir", default="fixtures/xquad/raw/xquad")
    parser.add_argument("--corpus-dir", default=".runtime/scale-corpus-20261216")
    parser.add_argument("--manifest", default="artifacts/scale/20261216/corpus-manifest.json")
    parser.add_argument("--delay", type=float, default=1.2)
    args = parser.parse_args(argv)

    xquad_titles = load_xquad_titles(Path(args.xquad_raw_dir))
    corpus_dir = Path(args.corpus_dir)
    manifest_path = Path(args.manifest)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    all_entries: list[dict[str, Any]] = []
    lang_stats: dict[str, Any] = {}

    for idx_lang, lang in enumerate(("tr", "en")):
        config = CONFIGS[lang]
        lang_seed = args.seed + idx_lang
        print(f"Fetching {args.per_lang} {lang} articles from {config} (seed={lang_seed})...", flush=True)
        articles, stats = fetch_language_articles(
            lang=lang,
            config=config,
            target_count=args.per_lang,
            seed=lang_seed,
            excluded_titles=xquad_titles,
            min_words=args.min_words,
            max_words=args.max_words,
            delay=args.delay,
        )
        lang_stats[lang] = stats
        out_sub = corpus_dir / lang
        out_sub.mkdir(parents=True, exist_ok=True)
        for i, art in enumerate(articles):
            rel_path = f"{lang}/wiki-{lang}-{i:04d}.md"
            content = f"# {art['title']}\n\n{art['body']}\n"
            raw = content.encode("utf-8")
            (corpus_dir / rel_path).write_bytes(raw)
            all_entries.append({
                "relative_path": rel_path,
                "lang": lang,
                "config": config,
                "row_idx": art["row_idx"],
                "wiki_id": art["wiki_id"],
                "title": art["title"],
                "word_count": art["word_count"],
                "sha256": hashlib.sha256(raw).hexdigest(),
            })
        print(f"Done {lang}: {stats}", flush=True)

    manifest = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": DATASET,
        "configs": CONFIGS,
        "seed": args.seed,
        "filters": {
            "min_words": args.min_words,
            "max_words_paragraph_boundary": args.max_words,
            "excluded_xquad_titles_count": len(xquad_titles),
        },
        "stats": lang_stats,
        "total_documents": len(all_entries),
        "documents": all_entries,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "total_documents": len(all_entries), "stats": lang_stats}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
