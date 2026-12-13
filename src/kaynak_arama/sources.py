"""Bounded UTF-8 source reading with raw-byte hashes and Unicode offsets."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import stat

from .errors import SourceSearchError
from .source_metadata import METADATA_FILE, document_metadata, parse_sidecar, validate_relationships


def sha256(payload):
    return hashlib.sha256(payload).hexdigest()


def archive_root(root):
    try:
        result = Path(root).expanduser().resolve(strict=True)
        if not result.is_dir():
            raise OSError("Not a directory")
        return result
    except (OSError, TypeError, ValueError) as exc:
        raise SourceSearchError("ARCHIVE_NOT_FOUND", "Archive directory not found.") from exc


def is_link(path):
    return path.is_symlink() or bool(getattr(path, "is_junction", lambda: False)())


def source_path(root, relative):
    """Resolve only a recorded POSIX relative path, rejecting linked components."""
    pure = PurePosixPath(relative)
    if (not relative or pure.is_absolute() or "\\" in relative
            or any(part in {"", ".", ".."} for part in relative.split("/"))):
        raise SourceSearchError("SOURCE_UNREADABLE", "Invalid source path in index.")
    candidate = Path(root)
    try:
        for part in pure.parts:
            candidate = candidate / part
            if is_link(candidate):
                raise SourceSearchError("SOURCE_UNREADABLE", "Linked source paths are excluded.")
        if not candidate.resolve(strict=False).is_relative_to(Path(root)):
            raise SourceSearchError("SOURCE_UNREADABLE", "Source is outside the archive.")
    except OSError as exc:
        raise SourceSearchError("SOURCE_UNREADABLE", "Source path cannot be inspected.") from exc
    return candidate


def read_bytes(root, relative):
    path = source_path(root, relative)
    flags = (os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
             | getattr(os, "O_NONBLOCK", 0))
    try:
        if not stat.S_ISREG(path.stat(follow_symlinks=False).st_mode):
            raise SourceSearchError("SOURCE_UNREADABLE", "Source is not a regular file.")
        fd = os.open(path, flags)
        with os.fdopen(fd, "rb") as stream:
            opened = os.fstat(stream.fileno())
            checked = source_path(root, relative).stat(follow_symlinks=False)
            if (not stat.S_ISREG(opened.st_mode)
                    or (opened.st_dev, opened.st_ino) != (checked.st_dev, checked.st_ino)):
                raise SourceSearchError("SOURCE_UNREADABLE", "Source changed during path validation.")
            return stream.read()
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise SourceSearchError("SOURCE_UNREADABLE", "Source cannot be read.") from exc


def decode_source(payload):
    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise SourceSearchError("SOURCE_UNREADABLE", "Source is not valid UTF-8.") from exc


def scan_sources(root, index_dir, *, include_metadata_state=False):
    root = archive_root(root)
    excluded_root = Path(index_dir).resolve(strict=False)
    documents, excluded = [], []
    try:
        sidecar_bytes = read_bytes(root, METADATA_FILE)
    except FileNotFoundError:
        sidecar_bytes = None
    sidecar = parse_sidecar(sidecar_bytes)

    def on_error(exc):
        raise SourceSearchError("SOURCE_UNREADABLE", "Archive traversal failed.") from exc

    for current, directories, filenames in os.walk(root, followlinks=False, onerror=on_error):
        base = Path(current)
        keep = []
        for name in sorted(directories):
            path = base / name
            reason = ("hidden" if name.startswith(".") else "linked" if is_link(path)
                      else "index" if path.resolve(strict=False).is_relative_to(excluded_root)
                      else None)
            if reason:
                excluded.append({"relative_path": path.relative_to(root).as_posix(), "reason": reason})
            else:
                keep.append(name)
        directories[:] = keep
        for name in sorted(filenames):
            path = base / name
            relative = path.relative_to(root).as_posix()
            reason = ("hidden" if name.startswith(".") else "linked" if is_link(path)
                      else "index" if path.resolve(strict=False).is_relative_to(excluded_root)
                      else "unsupported_extension" if path.suffix.casefold() not in {".md", ".txt"}
                      else None)
            if reason:
                excluded.append({"relative_path": relative, "reason": reason})
                continue
            try:
                payload = read_bytes(root, relative)
            except FileNotFoundError as exc:
                raise SourceSearchError("SOURCE_UNREADABLE", "Source vanished during indexing.") from exc
            text = decode_source(payload)
            metadata, body_start, origins = document_metadata(text, sidecar.get(relative))
            documents.append({"source_id": sha256(relative.encode("utf-8")),
                              "relative_path": relative, "text": text,
                              "content_sha256": sha256(payload), "metadata": metadata,
                              "metadata_source": origins, "body_start": body_start})
    documents.sort(key=lambda d: d["relative_path"])
    validate_relationships(documents)
    state = {"sidecar_sha256": sha256(sidecar_bytes) if sidecar_bytes is not None else None,
             "unmatched_paths": sorted(set(sidecar) - {doc["relative_path"] for doc in documents})}
    return (documents, excluded, state) if include_metadata_state else (documents, excluded)


def chunk_text(text, words=60, overlap=12):
    positions = list(re.finditer(r"\S+", text, re.UNICODE))
    chunks = []
    for offset in range(0, len(positions), words - overlap):
        last = min(offset + words, len(positions))
        start, end = positions[offset].start(), positions[last - 1].end()
        chunks.append({"start": start, "end": end, "text": text[start:end]})
        if last == len(positions):
            break
    return chunks


def exact_matches(query, text):
    """Literal, case-sensitive query tokens found in the real source text."""
    matches = []
    for token in sorted(set(re.findall(r"\w+", query, re.UNICODE))):
        for match in re.finditer(r"(?<!\w)" + re.escape(token) + r"(?!\w)", text, re.UNICODE):
            matches.append({"text": match.group(), "start": match.start(), "end": match.end()})
    return sorted(matches, key=lambda m: (m["start"], m["end"]))
