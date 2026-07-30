from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Iterator
from urllib.parse import urlsplit

from .errors import AnalysisError

GIT_URL_RE = re.compile(r"^(?:https?://|ssh://|git@)[^\s]+$")


@dataclass(slots=True)
class AcquiredTarget:
    root: Path
    origin: str
    target_type: str
    project_name: str
    commit: str | None
    dirty: bool | None


def _run_git(args: list[str], cwd: Path | None = None) -> str:
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            timeout=300,
        )
    except FileNotFoundError as exc:
        raise AnalysisError("git is required for repository targets") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or "git command failed").strip()
        raise AnalysisError(detail) from exc
    except subprocess.TimeoutExpired as exc:
        raise AnalysisError("git operation timed out") from exc
    return completed.stdout.strip()


def _reject_credentials(url: str) -> None:
    if url.startswith(("http://", "https://", "ssh://")):
        parsed = urlsplit(url)
        if parsed.username or parsed.password:
            raise AnalysisError("Credential-bearing repository URLs are not accepted")


def _project_name(value: str, root: Path) -> str:
    if GIT_URL_RE.match(value):
        tail = value.rstrip("/").rsplit("/", 1)[-1]
        return tail[:-4] if tail.endswith(".git") else tail
    return root.name


def _git_metadata(root: Path) -> tuple[str | None, bool | None]:
    try:
        commit = _run_git(["rev-parse", "HEAD"], root)
        dirty = bool(_run_git(["status", "--porcelain"], root))
        return commit, dirty
    except AnalysisError:
        return None, None


@contextmanager
def acquire_target(target: str | Path, ref: str | None = None) -> Iterator[AcquiredTarget]:
    raw = str(target)
    if GIT_URL_RE.match(raw):
        _reject_credentials(raw)
        temporary = Path(tempfile.mkdtemp(prefix="solidig-repo-"))
        repository = temporary / "repository"
        args = [
            "clone",
            "--depth",
            "1",
            "--no-tags",
        ]
        if ref:
            args.extend(["--branch", ref])
        args.extend([raw, str(repository)])
        try:
            _run_git(args)
            gitmodules = repository / ".gitmodules"
            if gitmodules.is_file():
                for line in gitmodules.read_text(encoding="utf-8", errors="replace").splitlines():
                    if line.strip().startswith("url") and "=" in line:
                        _reject_credentials(line.split("=", 1)[1].strip())
            # Some pinned submodules cannot be satisfied by the shallow clone. Retry safely.
            try:
                _run_git(["submodule", "update", "--init", "--recursive", "--depth", "1"], repository)
            except AnalysisError:
                _run_git(["submodule", "update", "--init", "--recursive"], repository)
            commit, dirty = _git_metadata(repository)
            yield AcquiredTarget(repository, raw, "git", _project_name(raw, repository), commit, dirty)
        finally:
            shutil.rmtree(temporary, ignore_errors=True)
        return

    root = Path(raw).expanduser().resolve()
    if ref:
        raise AnalysisError("--ref is only valid for Git repository URLs")
    commit, dirty = _git_metadata(root) if root.is_dir() else (None, None)
    yield AcquiredTarget(root, str(root), "local", _project_name(raw, root), commit, dirty)
