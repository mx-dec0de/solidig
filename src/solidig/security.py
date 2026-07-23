from __future__ import annotations

import os
from pathlib import Path

from .acquisition import GIT_URL_RE
from .errors import AnalysisError


def allowed_roots() -> list[Path]:
    raw = os.getenv("SOLIDIG_ALLOWED_ROOTS", "")
    if not raw.strip():
        return [Path.cwd().resolve()]
    roots = [Path(item).expanduser().resolve() for item in raw.split(os.pathsep) if item.strip()]
    return roots or [Path.cwd().resolve()]


def validate_service_target(target: str) -> None:
    if GIT_URL_RE.match(target):
        if os.getenv("SOLIDIG_ALLOW_REMOTE", "0") != "1":
            raise AnalysisError(
                "Remote repository scanning is disabled for services; set SOLIDIG_ALLOW_REMOTE=1 to enable it"
            )
        return
    resolved = Path(target).expanduser().resolve()
    for root in allowed_roots():
        try:
            resolved.relative_to(root)
            return
        except ValueError:
            continue
    roots = ", ".join(str(root) for root in allowed_roots())
    raise AnalysisError(f"Target is outside SOLIDIG_ALLOWED_ROOTS: {roots}")


def validate_service_path(path: str) -> Path:
    resolved = Path(path).expanduser().resolve()
    for root in allowed_roots():
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue
    roots = ", ".join(str(root) for root in allowed_roots())
    raise AnalysisError(f"Path is outside SOLIDIG_ALLOWED_ROOTS: {roots}")
