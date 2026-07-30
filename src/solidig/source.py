from __future__ import annotations

import fnmatch
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Iterable

from .errors import AnalysisError


@dataclass(slots=True)
class SourceDocument:
    path: Path
    relative_path: str
    text: str
    masked: str
    lines_total: int
    lines_code: int
    lines_comment: int


def mask_comments_and_strings(text: str) -> tuple[str, int, int]:
    """Mask comments and quoted strings while preserving offsets and line breaks."""
    out = list(text)
    state = "normal"
    escaped = False
    comment_lines: set[int] = set()
    code_lines: set[int] = set()
    line = 1
    i = 0

    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""

        if ch == "\n":
            if state == "line_comment":
                state = "normal"
            line += 1
            escaped = False
            i += 1
            continue

        if state == "normal":
            if ch == "/" and nxt == "/":
                state = "line_comment"
                comment_lines.add(line)
                out[i] = out[i + 1] = " "
                i += 2
                continue
            if ch == "/" and nxt == "*":
                state = "block_comment"
                comment_lines.add(line)
                out[i] = out[i + 1] = " "
                i += 2
                continue
            if ch in {"'", '"'}:
                state = "single_string" if ch == "'" else "double_string"
                out[i] = " "
                code_lines.add(line)
                i += 1
                continue
            if not ch.isspace():
                code_lines.add(line)
            i += 1
            continue

        if state == "line_comment":
            comment_lines.add(line)
            out[i] = " "
            i += 1
            continue

        if state == "block_comment":
            comment_lines.add(line)
            if ch == "*" and nxt == "/":
                out[i] = out[i + 1] = " "
                state = "normal"
                i += 2
            else:
                out[i] = " "
                i += 1
            continue

        # String states
        out[i] = " "
        code_lines.add(line)
        if escaped:
            escaped = False
        elif ch == "\\":
            escaped = True
        elif (state == "single_string" and ch == "'") or (
            state == "double_string" and ch == '"'
        ):
            state = "normal"
        i += 1

    return "".join(out), len(code_lines), len(comment_lines)


def load_document(path: Path, root: Path) -> SourceDocument:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8", errors="replace")
    masked, code_lines, comment_lines = mask_comments_and_strings(text)
    return SourceDocument(
        path=path,
        relative_path=path.relative_to(root).as_posix(),
        text=text,
        masked=masked,
        lines_total=text.count("\n") + (1 if text else 0),
        lines_code=code_lines,
        lines_comment=comment_lines,
    )


def _is_excluded(relative: str, exclude_globs: list[str]) -> bool:
    normalized = relative.replace("\\", "/")
    return any(
        fnmatch.fnmatch(normalized, pattern) or Path(normalized).match(pattern)
        for pattern in exclude_globs
    )


def discover_solidity_files(
    target: str | Path,
    source_dirs: list[str],
    exclude_dirs: list[str],
    exclude_globs: list[str],
    include_tests: bool,
) -> tuple[Path, list[Path], list[str]]:
    root = Path(target).expanduser().resolve()
    if not root.is_dir():
        raise AnalysisError(f"Target directory does not exist: {root}")

    warnings: list[str] = []
    selected_roots: list[Path] = []
    for item in source_dirs:
        candidate = (root / item).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise AnalysisError(f"Source directory escapes target root: {item}") from exc
        if candidate.is_dir():
            selected_roots.append(candidate)
    if not selected_roots:
        selected_roots = [root]
        warnings.append(
            "Configured source directories were not found; the target root was scanned instead."
        )

    excluded_names = set(exclude_dirs)
    files: list[Path] = []
    for source_root in selected_roots:
        for path in source_root.rglob("*.sol"):
            resolved_path = path.resolve()
            try:
                relative_path = resolved_path.relative_to(root)
            except ValueError:
                display = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
                warnings.append(f"Skipped escaping symlink: {display}")
                continue
            relative = relative_path.as_posix()
            if any(part in excluded_names for part in relative_path.parts[:-1]):
                continue
            if not include_tests and _is_excluded(relative, exclude_globs):
                continue
            files.append(resolved_path)

    files = sorted(set(files), key=lambda item: item.relative_to(root).as_posix())
    if not files:
        raise AnalysisError(f"No Solidity files found under {root}")
    return root, files, warnings


def source_tree_hash(root: Path, files: Iterable[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(files, key=lambda item: item.relative_to(root).as_posix()):
        relative = path.relative_to(root).as_posix().encode()
        digest.update(len(relative).to_bytes(4, "big"))
        digest.update(relative)
        content = path.read_bytes()
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


def line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, max(0, offset)) + 1


def find_matching(text: str, opening: int, open_char: str, close_char: str) -> int | None:
    depth = 0
    for index in range(opening, len(text)):
        char = text[index]
        if char == open_char:
            depth += 1
        elif char == close_char:
            depth -= 1
            if depth == 0:
                return index
    return None


def split_top_level(value: str, delimiter: str = ",") -> list[str]:
    parts: list[str] = []
    start = 0
    depths = {"(": 0, "[": 0, "{": 0}
    closing = {")": "(", "]": "[", "}": "{"}
    for index, char in enumerate(value):
        if char in depths:
            depths[char] += 1
        elif char in closing:
            key = closing[char]
            depths[key] = max(0, depths[key] - 1)
        elif char == delimiter and all(depth == 0 for depth in depths.values()):
            parts.append(value[start:index].strip())
            start = index + 1
    tail = value[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def has_adjacent_natspec(text: str, declaration_offset: int) -> bool:
    prefix = text[:declaration_offset]
    lines = prefix.splitlines()
    index = len(lines) - 1
    while index >= 0 and not lines[index].strip():
        index -= 1
    if index < 0:
        return False
    stripped = lines[index].strip()
    if stripped.startswith("///"):
        return True
    if stripped.endswith("*/"):
        while index >= 0:
            if "/**" in lines[index]:
                return True
            if "/*" in lines[index] and "/**" not in lines[index]:
                return False
            index -= 1
    return False


_IDENTIFIER = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")


def identifiers(value: str) -> list[str]:
    return _IDENTIFIER.findall(value)
