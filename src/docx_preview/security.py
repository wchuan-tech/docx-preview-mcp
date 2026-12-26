"""Shared .docx file validation and thread-safe 128-bit LRU token registry."""

from __future__ import annotations

import secrets
import stat
import threading
from collections import OrderedDict
from pathlib import Path

ZIP_MAGIC = b"PK\x03\x04"
MAX_DOCX_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB
MAX_TOKENS = 50


def validate_docx_file(file_path: Path, max_size_bytes: int = MAX_DOCX_SIZE_BYTES) -> Path:
    """Validate that file_path is a non-symlink regular .docx file within size limit with ZIP magic bytes."""
    raw = Path(file_path)
    if raw.is_symlink():
        raise ValueError(f"Symlinks are not allowed: {raw}")

    try:
        lstat_res = raw.lstat()
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"File not found: {raw}") from exc

    if not stat.S_ISREG(lstat_res.st_mode):
        raise ValueError(f"Target is not a regular file: {raw}")

    resolved = raw.resolve()
    if resolved.is_symlink() or not resolved.is_file():
        raise ValueError(f"Invalid target file: {raw}")

    if resolved.suffix.lower() != ".docx":
        raise ValueError(f"Only .docx files are supported (got: {resolved.suffix or 'none'})")

    file_size = lstat_res.st_size
    if file_size <= 0:
        raise ValueError(f"Empty file is not a valid .docx document: {resolved.name}")
    if file_size > max_size_bytes:
        limit_mb = max_size_bytes // (1024 * 1024)
        raise ValueError(f"File exceeds size limit ({limit_mb} MB): {resolved.name}")

    with resolved.open("rb") as fp:
        magic = fp.read(4)
    if magic != ZIP_MAGIC:
        raise ValueError(f"Invalid file header (not a valid ZIP/.docx archive): {resolved.name}")

    return resolved


def read_docx_bytes(
    file_path: Path,
    max_size_bytes: int = MAX_DOCX_SIZE_BYTES,
) -> tuple[Path, bytes]:
    """Re-validate and read .docx bytes with an upper bound to defend against TOCTOU / oversized swaps."""
    validated = validate_docx_file(file_path, max_size_bytes=max_size_bytes)
    with validated.open("rb") as fp:
        data = fp.read(max_size_bytes + 1)
    if len(data) > max_size_bytes:
        limit_mb = max_size_bytes // (1024 * 1024)
        raise ValueError(f"File exceeds size limit ({limit_mb} MB): {validated.name}")
    if not data.startswith(ZIP_MAGIC):
        raise ValueError(f"Invalid file header (not a valid ZIP/.docx archive): {validated.name}")
    return validated, data


class DocxTokenRegistry:
    """Thread-safe LRU mapping between 128-bit random tokens and validated .docx file paths."""

    def __init__(self, max_tokens: int = MAX_TOKENS) -> None:
        self._max_tokens = max_tokens
        self._lock = threading.Lock()
        self._token_to_path: OrderedDict[str, Path] = OrderedDict()
        self._path_to_token: dict[Path, str] = {}

    def register(self, docx_path: Path) -> tuple[str, Path]:
        resolved = validate_docx_file(docx_path)
        with self._lock:
            token = self._path_to_token.get(resolved)
            if token is not None and token in self._token_to_path:
                self._token_to_path.move_to_end(token)
            else:
                token = secrets.token_urlsafe(16)
                self._token_to_path[token] = resolved
                self._path_to_token[resolved] = token
                while len(self._token_to_path) > self._max_tokens:
                    evicted_token, evicted_path = self._token_to_path.popitem(last=False)
                    if self._path_to_token.get(evicted_path) == evicted_token:
                        self._path_to_token.pop(evicted_path, None)
        return token, resolved

    def resolve(self, token: str) -> Path | None:
        clean = token.strip()
        if not clean:
            return None
        with self._lock:
            path = self._token_to_path.get(clean)
            if path is not None:
                self._token_to_path.move_to_end(clean)
            return path

    def list_recent(self, limit: int = 10) -> list[dict[str, object]]:
        with self._lock:
            items = list(reversed(self._token_to_path.items()))[:limit]
        recent: list[dict[str, object]] = []
        for token, path in items:
            try:
                size_bytes = path.stat().st_size if path.is_file() else 0
            except OSError:
                continue
            recent.append(
                {
                    "token": token,
                    "filename": path.name,
                    "path": str(path),
                    "size_bytes": size_bytes,
                }
            )
        return recent

    def __len__(self) -> int:
        with self._lock:
            return len(self._token_to_path)

    def clear(self) -> None:
        with self._lock:
            self._token_to_path.clear()
            self._path_to_token.clear()


REGISTRY = DocxTokenRegistry(max_tokens=MAX_TOKENS)
