from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class Contribution:
    metric: str
    dimension: str
    count: float
    weight: float
    points: float
    explanation: str


@dataclass(slots=True)
class FunctionResult:
    name: str
    kind: str
    line_start: int
    line_end: int
    visibility: str | None
    mutability: str | None
    payable: bool
    modifiers: list[str]
    metrics: dict[str, float]
    dimensions: dict[str, float]
    points: float
    max_nesting: int
    natspec: bool
    reasons: list[str]


@dataclass(slots=True)
class FileResult:
    path: str
    folder: str
    lines_total: int
    lines_code: int
    lines_comment: int
    metrics: dict[str, float]
    dimensions: dict[str, float]
    points: float
    points_per_code_line: float
    functions: list[FunctionResult]
    contributions: list[Contribution]
    explanation: str
    signals: dict[str, Any]


@dataclass(slots=True)
class FolderResult:
    path: str
    file_count: int
    lines_code: int
    points: float
    share_percent: float
    dimensions: dict[str, float]
    explanation: str


@dataclass(slots=True)
class ProjectReport:
    schema_version: str
    tool_version: str
    project_name: str
    target: str
    generated_at: str
    source_hash: str
    profile_name: str
    profile_version: str
    scope: dict[str, Any]
    totals: dict[str, Any]
    dimensions: dict[str, float]
    estimates: dict[str, Any]
    signals: dict[str, Any]
    folders: list[FolderResult]
    files: list[FileResult]
    warnings: list[str] = field(default_factory=list)
    methodology: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
