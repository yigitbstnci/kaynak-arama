"""Heading/paragraph-aware raw spans with separate, deterministic index context."""
from __future__ import annotations

from bisect import bisect_right
import re

CONTEXT_POLICY = {"name": "markdown-heading-context", "version": 1,
                  "paragraph_end_preferred": True, "overlap_across_sections": False,
                  "max_context_chars": 512, "renderer": "literal-then-context-v1"}


def _sections(text, body_start):
    """ATX and Setext headings, ignoring fenced code; offsets stay in raw text."""
    lines = text[body_start:].splitlines(keepends=True)
    offsets, cursor = [], body_start
    for line in lines:
        offsets.append(cursor)
        cursor += len(line)
    headings, fence = [], None
    index = 0
    while index < len(lines):
        line = lines[index].rstrip("\r\n").lstrip("\ufeff" if offsets[index] == 0 else "")
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            value = marker.group(1)
            if fence is None:
                fence = (value[0], len(value))
            elif value[0] == fence[0] and len(value) >= fence[1] and not line[marker.end():].strip():
                fence = None
            index += 1
            continue
        if fence is None:
            match = re.match(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$", line)
            if match:
                title = re.sub(r"(?:^|[ \t]+)#+[ \t]*$", "", match.group(2) or "").strip()
                headings.append((offsets[index], len(match.group(1)), title))
            elif index + 1 < len(lines) and line.strip():
                underline = re.fullmatch(r" {0,3}(=+|-+)[ \t]*", lines[index + 1].rstrip("\r\n"))
                if underline:
                    headings.append((offsets[index], 1 if underline.group(1)[0] == "=" else 2, line.strip()))
                    index += 1
        index += 1
    first_title = next((title for _, level, title in headings if level == 1 and title), None)
    sections, chain, start = [], [], body_start
    for position, level, title in headings:
        if position > start:
            sections.append((start, position, [entry[1] for entry in chain if entry[1]]))
        chain = [entry for entry in chain if entry[0] < level]
        chain.append((level, title))
        start = position
    if start < len(text):
        sections.append((start, len(text), [entry[1] for entry in chain if entry[1]]))
    return first_title, sections


def contextual_chunks(text, *, relative_path, metadata, body_start=0, words=60, overlap=12):
    markdown = relative_path.casefold().endswith(".md")
    first_title, sections = _sections(text, body_start) if markdown else (None, [(body_start, len(text), [])])
    title = metadata.get("title") or first_title
    if not sections and text[body_start:].strip():
        sections = [(body_start, len(text), [])]
    result = []
    for section_start, section_end, path in sections:
        raw = text[section_start:section_end]
        positions = list(re.finditer(r"\S+", raw, re.UNICODE))
        if not positions:
            continue
        newline = r"(?:\r\n|\n|\r(?!\n))"
        paragraph_positions = [match.start() for match in re.finditer(newline + r"[ \t]*" + newline, raw)]
        word_ends = [word.end() for word in positions]
        ends = sorted({bisect_right(word_ends, point) for point in paragraph_positions})
        start, previous_end = 0, 0
        while start < len(positions):
            end = min(start + words, len(positions))
            if markdown and end < len(positions):
                candidates = [point for point in ends if max(previous_end, start + overlap) < point <= end]
                if candidates:
                    end = max(candidates)
            left = section_start + positions[start].start()
            right = section_start + positions[end - 1].end()
            parts = []
            if title:
                parts.append("Document: " + title)
            if path:
                parts.append("Section: " + " > ".join(path))
            full_context = "\n".join(parts)
            limit = CONTEXT_POLICY["max_context_chars"]
            prefix = full_context if len(full_context) <= limit else full_context[:128] + "\n…\n" + full_context[-(limit - 131):]
            literal = text[left:right]
            result.append({"start": left, "end": right, "text": literal,
                           "embedding_text": literal + "\n\n" + prefix if prefix else literal,
                           "context": {"document_title": title, "heading_path": path,
                                       "embedding_context": prefix,
                                       "prefix_truncated": len(prefix) != len(full_context)}})
            if end == len(positions):
                break
            previous_end = end
            start = max(start + 1, end - overlap)
    return result
