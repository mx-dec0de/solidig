from __future__ import annotations

import math
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .version import __version__
from .acquisition import acquire_target
from .config import flatten_weights, load_config
from .models import Contribution, FileResult, FolderResult, FunctionResult, ProjectReport
from .source import (
    SourceDocument,
    discover_solidity_files,
    find_matching,
    has_adjacent_natspec,
    identifiers,
    line_number,
    load_document,
    source_tree_hash,
    split_top_level,
)

CONTRACT_RE = re.compile(
    r"\b(?:(?P<abstract>abstract)\s+)?(?P<kind>contract|interface|library)\s+"
    r"(?P<name>[A-Za-z_$][A-Za-z0-9_$]*)"
)
CALLABLE_RE = re.compile(
    r"\b(?:function\s+(?P<function>[A-Za-z_$][A-Za-z0-9_$]*)|"
    r"modifier\s+(?P<modifier>[A-Za-z_$][A-Za-z0-9_$]*)|"
    r"(?P<special>constructor|receive|fallback))\s*\("
)
STRUCT_ENUM_RE = re.compile(r"\b(?:struct|enum)\s+[A-Za-z_$][A-Za-z0-9_$]*\s*\{")
PRIMITIVES = {
    "address",
    "bool",
    "string",
    "bytes",
    "byte",
    "int",
    "uint",
    "fixed",
    "ufixed",
}
KNOWN_MEMBER_CALLS = {
    "push",
    "pop",
    "length",
    "add",
    "sub",
    "mul",
    "div",
    "mod",
    "min",
    "max",
    "encode",
    "encodePacked",
    "encodeWithSelector",
    "encodeWithSignature",
    "decode",
    "call",
    "staticcall",
    "delegatecall",
    "transfer",
    "send",
}


@dataclass(slots=True)
class ContractSpan:
    kind: str
    name: str
    abstract: bool
    start: int
    body_start: int
    body_end: int
    inheritance: list[str]
    natspec: bool


@dataclass(slots=True)
class CallableSpan:
    kind: str
    name: str
    start: int
    params_start: int
    params_end: int
    signature_end: int
    body_start: int | None
    body_end: int | None
    signature: str
    args: str
    returns: str
    natspec: bool


def _counter() -> defaultdict[str, float]:
    return defaultdict(float)


def _parse_contracts(doc: SourceDocument) -> list[ContractSpan]:
    contracts: list[ContractSpan] = []
    for match in CONTRACT_RE.finditer(doc.masked):
        body_start = doc.masked.find("{", match.end())
        if body_start < 0:
            continue
        body_end = find_matching(doc.masked, body_start, "{", "}")
        if body_end is None:
            continue
        header = doc.masked[match.end() : body_start]
        inheritance: list[str] = []
        inheritance_match = re.search(r"\bis\s+(.+)", header, re.S)
        if inheritance_match:
            for item in split_top_level(inheritance_match.group(1)):
                names = identifiers(item)
                if names:
                    inheritance.append(names[0])
        contracts.append(
            ContractSpan(
                kind=match.group("kind"),
                name=match.group("name"),
                abstract=bool(match.group("abstract")),
                start=match.start(),
                body_start=body_start,
                body_end=body_end,
                inheritance=inheritance,
                natspec=has_adjacent_natspec(doc.text, match.start()),
            )
        )
    return contracts


def _find_signature_end(masked: str, params_end: int) -> tuple[int, int | None, int | None]:
    paren_depth = 0
    bracket_depth = 0
    index = params_end + 1
    while index < len(masked):
        char = masked[index]
        if char == "(":
            paren_depth += 1
        elif char == ")":
            paren_depth = max(0, paren_depth - 1)
        elif char == "[":
            bracket_depth += 1
        elif char == "]":
            bracket_depth = max(0, bracket_depth - 1)
        elif char == ";" and paren_depth == 0 and bracket_depth == 0:
            return index, None, None
        elif char == "{" and paren_depth == 0 and bracket_depth == 0:
            body_end = find_matching(masked, index, "{", "}")
            return index, index, body_end
        index += 1
    return len(masked) - 1, None, None


def _extract_returns(signature: str) -> str:
    match = re.search(r"\breturns\s*\(", signature)
    if not match:
        return ""
    opening = signature.find("(", match.start())
    closing = find_matching(signature, opening, "(", ")")
    return signature[opening + 1 : closing] if closing is not None else ""


def _parse_callables(doc: SourceDocument) -> list[CallableSpan]:
    callables: list[CallableSpan] = []
    for match in CALLABLE_RE.finditer(doc.masked):
        opening = doc.masked.find("(", match.start(), match.end() + 1)
        params_end = find_matching(doc.masked, opening, "(", ")") if opening >= 0 else None
        if params_end is None:
            continue
        signature_end, body_start, body_end = _find_signature_end(doc.masked, params_end)
        if body_start is not None and body_end is None:
            continue
        kind = "function"
        name = match.group("function") or ""
        if match.group("modifier"):
            kind = "modifier"
            name = match.group("modifier")
        elif match.group("special"):
            kind = match.group("special")
            name = kind
        signature = doc.masked[match.start() : signature_end]
        callables.append(
            CallableSpan(
                kind=kind,
                name=name,
                start=match.start(),
                params_start=opening,
                params_end=params_end,
                signature_end=signature_end,
                body_start=body_start,
                body_end=body_end,
                signature=signature,
                args=doc.masked[opening + 1 : params_end],
                returns=_extract_returns(signature),
                natspec=has_adjacent_natspec(doc.text, match.start()),
            )
        )
    return callables


def _type_metrics(value: str, metrics: defaultdict[str, float]) -> None:
    cleaned = value.strip()
    if not cleaned:
        return
    if "mapping" in cleaned:
        metrics["mapping"] += 1
    if "[" in cleaned:
        metrics["array"] += 1
    if re.search(r"\b(?:string|bytes)\b|\[\s*\]", cleaned):
        metrics["dynamic_type"] += 1
    words = identifiers(cleaned)
    first = words[0] if words else ""
    primitive = first in PRIMITIVES or re.fullmatch(r"u?int\d*", first) or re.fullmatch(
        r"bytes\d+", first
    )
    if first and first not in {"mapping", "function"} and not primitive:
        metrics["custom_type"] += 1


def _parse_state_variables(
    doc: SourceDocument,
    contracts: list[ContractSpan],
    callables: list[CallableSpan],
) -> tuple[defaultdict[str, float], set[str]]:
    metrics = _counter()
    names: set[str] = set()
    masked = list(doc.masked)
    spans: list[tuple[int, int]] = []
    for callable_span in callables:
        if callable_span.body_start is not None and callable_span.body_end is not None:
            spans.append((callable_span.start, callable_span.body_end + 1))
        else:
            spans.append((callable_span.start, callable_span.signature_end + 1))
    for match in STRUCT_ENUM_RE.finditer(doc.masked):
        opening = doc.masked.find("{", match.start(), match.end() + 1)
        closing = find_matching(doc.masked, opening, "{", "}") if opening >= 0 else None
        if closing is not None:
            spans.append((match.start(), closing + 1))
    for start, end in spans:
        masked[start:end] = " " * (end - start)
    stripped = "".join(masked)

    qualifiers = {
        "public",
        "private",
        "internal",
        "external",
        "constant",
        "immutable",
        "transient",
        "override",
    }
    excluded_starts = (
        "event ",
        "error ",
        "using ",
        "import ",
        "pragma ",
        "return ",
        "emit ",
        "type ",
    )

    for contract in contracts:
        body = stripped[contract.body_start + 1 : contract.body_end]
        for raw_statement in body.split(";"):
            statement = " ".join(raw_statement.split())
            if not statement or statement.startswith(excluded_starts):
                continue
            if "{" in statement or "}" in statement or statement.startswith("function "):
                continue
            left = statement.split("=", 1)[0].strip()
            tokens = identifiers(left)
            filtered = [token for token in tokens if token not in qualifiers]
            if len(filtered) < 2:
                continue
            name = filtered[-1]
            type_part = left[: left.rfind(name)].strip()
            if not type_part or type_part.endswith("."):
                continue
            metrics["state_variable"] += 1
            names.add(name)
            _type_metrics(type_part, metrics)
            if re.search(r"\bconstant\b", left):
                metrics["constant"] += 1
            if re.search(r"\bimmutable\b", left):
                metrics["immutable"] += 1
            if re.search(r"\btransient\b", left):
                metrics["transient"] += 1
    return metrics, names


def _count_arguments(value: str, metrics: defaultdict[str, float], metric: str) -> int:
    entries = split_top_level(value)
    for entry in entries:
        if entry:
            metrics[metric] += 1
            _type_metrics(entry, metrics)
    return len(entries)


def _max_block_nesting(body: str) -> int:
    depth = 0
    maximum = 0
    for char in body:
        if char == "{":
            depth += 1
            maximum = max(maximum, depth)
        elif char == "}":
            depth = max(0, depth - 1)
    return maximum


def _has_direct_recursive_call(body: str, function_name: str) -> bool:
    pattern = re.compile(rf"\b{re.escape(function_name)}\s*\(")
    for match in pattern.finditer(body):
        if not body[: match.start()].rstrip().endswith("."):
            return True
    return False


def _function_metrics(
    doc: SourceDocument,
    span: CallableSpan,
    state_names: set[str],
    config: dict[str, Any],
) -> tuple[defaultdict[str, float], dict[str, Any]]:
    metrics = _counter()
    metrics[span.kind] += 1
    _count_arguments(span.args, metrics, "argument")
    _count_arguments(span.returns, metrics, "return_value")

    signature = span.signature
    visibility = next(
        (item for item in ("external", "public", "internal", "private") if re.search(fr"\b{item}\b", signature)),
        None,
    )
    mutability = next(
        (item for item in ("pure", "view") if re.search(fr"\b{item}\b", signature)),
        None,
    )
    payable = bool(re.search(r"\bpayable\b", signature))
    if visibility:
        metrics[f"{visibility}_visibility"] += 1
    if payable:
        metrics["payable"] += 1
    if re.search(r"\bvirtual\b", signature):
        metrics["virtual"] += 1
    override_match = re.search(r"\boverride(?:\s*\(([^)]*)\))?", signature)
    if override_match:
        metrics["override"] += max(1, len(split_top_level(override_match.group(1) or "")))

    modifiers: list[str] = []
    after_params = signature[span.params_end - span.start + 1 :]
    after_params = re.sub(r"\breturns\s*\([^)]*\)", " ", after_params, flags=re.S)
    after_params = re.sub(r"\boverride(?:\s*\([^)]*\))?", " ", after_params, flags=re.S)
    after_params = re.sub(
        r"\b(?:external|public|internal|private|pure|view|payable|virtual)\b",
        " ",
        after_params,
    )
    for modifier_match in re.finditer(
        r"\b([A-Za-z_$][A-Za-z0-9_$]*)\b(?:\s*\([^)]*\))?",
        after_params,
        flags=re.S,
    ):
        modifiers.append(modifier_match.group(1))
    metrics["modifier_use"] += len(modifiers)

    public_surface = visibility in {"public", "external"} or span.kind in {"receive", "fallback"}
    if public_surface and not span.natspec:
        metrics["missing_natspec"] += 1

    body = ""
    if span.body_start is not None and span.body_end is not None:
        body = doc.masked[span.body_start + 1 : span.body_end]
    if body:
        pattern_counts = {
            "if": r"\bif\s*\(",
            "for": r"\bfor\s*\(",
            "while": r"\bwhile\s*\(",
            "do_while": r"\bdo\s*\{",
            "try_catch": r"\btry\b",
            "require": r"\brequire\s*\(",
            "assert": r"\bassert\s*\(",
            "revert": r"\brevert\b",
            "emit": r"\bemit\b",
            "new_contract": r"\bnew\s+[A-Za-z_$][A-Za-z0-9_$.]*(?:\s*\{[^}]*\})?\s*\(",
            "create2": r"\bcreate2\b",
            "staticcall": r"\.\s*staticcall\s*(?:\{|\()",
            "delegatecall": r"\.\s*delegatecall\s*(?:\{|\()",
            "low_level_call": r"\.\s*call\s*(?:\{|\()",
            "transfer_send": r"\.\s*(?:transfer|send)\s*\(",
            "selfdestruct": r"\bselfdestruct\s*\(",
            "assembly": r"\bassembly\b",
            "unchecked": r"\bunchecked\s*\{",
            "abi_encode_packed": r"\babi\.encodePacked\s*\(",
            "abi_encode": r"\babi\.(?:encode|encodeWithSelector|encodeWithSignature)\s*\(",
            "abi_decode": r"\babi\.decode\s*\(",
            "tx_origin": r"\btx\.origin\b",
            "block_context": r"\bblock\.(?:timestamp|number|hash|prevrandao|basefee|chainid|coinbase|gaslimit)\b",
            "msg_value": r"\bmsg\.value\b",
            "delete": r"\bdelete\b",
        }
        for metric, pattern in pattern_counts.items():
            metrics[metric] += len(re.findall(pattern, body))
        # A do/while contains the token ``while`` but represents one loop construct.
        metrics["while"] = max(0, metrics["while"] - metrics["do_while"])
        metrics["ternary"] += body.count("?")
        metrics["bitwise"] += len(re.findall(r"(?<![&|])(?:<<|>>|&|\||\^|~)(?![&|])", body))
        if span.kind == "function" and span.name and _has_direct_recursive_call(body, span.name):
            metrics["recursion"] += 1

        member_calls = re.findall(r"\.\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*\(", body)
        metrics["external_call"] += sum(1 for name in member_calls if name not in KNOWN_MEMBER_CALLS)

        for state_name in state_names:
            assignment = re.compile(
                fr"\b{re.escape(state_name)}(?:\s*\[[^\]]+\]|\.[A-Za-z_$][A-Za-z0-9_$]*)*\s*"
                r"(?:\+\+|--|[+\-*/%&|^]?=(?!=))"
            )
            metrics["storage_write"] += len(assignment.findall(body))

    start_line = line_number(doc.text, span.start)
    end_offset = span.body_end if span.body_end is not None else span.signature_end
    end_line = line_number(doc.text, end_offset)
    function_lines = max(1, end_line - start_line + 1)
    thresholds = config["thresholds"]
    if function_lines >= thresholds["function_very_long_lines"]:
        metrics["very_long_function"] += 1
    elif function_lines >= thresholds["function_long_lines"]:
        metrics["long_function"] += 1

    nesting = _max_block_nesting(body)
    if nesting > thresholds["nesting_warn"]:
        metrics["max_nesting_excess"] += nesting - thresholds["nesting_warn"]

    details = {
        "visibility": visibility,
        "mutability": mutability,
        "payable": payable,
        "modifiers": sorted(set(modifiers)),
        "line_start": start_line,
        "line_end": end_line,
        "max_nesting": nesting,
        "natspec": span.natspec,
    }
    return metrics, details


def _apply_scoring(
    metrics: dict[str, float], config: dict[str, Any]
) -> tuple[dict[str, float], list[Contribution], float]:
    weights, metric_dimensions = flatten_weights(config)
    explanations = config.get("metric_explanations", {})
    dimensions: defaultdict[str, float] = defaultdict(float)
    contributions: list[Contribution] = []
    total = 0.0
    for metric in sorted(metrics):
        count = float(metrics[metric])
        if count == 0 or metric not in weights:
            continue
        weight = weights[metric]
        points = count * weight
        dimension = metric_dimensions[metric]
        dimensions[dimension] += points
        total += points
        contributions.append(
            Contribution(
                metric=metric,
                dimension=dimension,
                count=count,
                weight=weight,
                points=points,
                explanation=explanations.get(metric, metric.replace("_", " ").capitalize()),
            )
        )
    return dict(sorted(dimensions.items())), contributions, round(total, 2)


def _dominant_reasons(contributions: list[Contribution], limit: int = 5) -> list[str]:
    ranked = sorted(contributions, key=lambda item: (-item.points, item.metric))[:limit]
    return [
        f"{item.metric.replace('_', ' ')}: {item.count:g} × {item.weight:g} = {item.points:g}"
        for item in ranked
    ]


def _file_explanation(path: str, metrics: dict[str, float], dimensions: dict[str, float]) -> str:
    roles: list[str] = []
    if metrics.get("interface"):
        roles.append("interface surface")
    if metrics.get("library"):
        roles.append("shared library logic")
    if metrics.get("contract") or metrics.get("abstract_contract"):
        roles.append("contract implementation")
    if not roles:
        roles.append("Solidity support source")
    dominant = max(dimensions, key=dimensions.get) if dimensions else "volume"
    return (
        f"{path} is classified as {', '.join(roles)}. Its largest measured review dimension "
        f"is {dominant.replace('_', ' ')}. This description is structural, not a semantic security conclusion."
    )


def _analyze_file(doc: SourceDocument, config: dict[str, Any]) -> FileResult:
    file_metrics = _counter()
    file_metrics["file"] = 1
    contracts = _parse_contracts(doc)
    callables = _parse_callables(doc)

    file_metrics["import"] += len(re.findall(r"\bimport\b", doc.masked))
    file_metrics["using_directive"] += len(re.findall(r"\busing\b.+?\bfor\b", doc.masked, re.S))
    file_metrics["event"] += len(re.findall(r"\bevent\s+[A-Za-z_$]", doc.masked))
    file_metrics["error"] += len(re.findall(r"\berror\s+[A-Za-z_$]", doc.masked))
    file_metrics["struct"] += len(re.findall(r"\bstruct\s+[A-Za-z_$]", doc.masked))
    file_metrics["enum"] += len(re.findall(r"\benum\s+[A-Za-z_$]", doc.masked))
    file_metrics["user_defined_value_type"] += len(
        re.findall(r"\btype\s+[A-Za-z_$][A-Za-z0-9_$]*\s+is\s+", doc.masked)
    )
    file_metrics["custom_storage_layout"] += len(re.findall(r"\blayout\s+at\s+", doc.masked))

    for contract in contracts:
        if contract.kind == "contract":
            file_metrics["abstract_contract" if contract.abstract else "contract"] += 1
        else:
            file_metrics[contract.kind] += 1
        file_metrics["inheritance"] += len(contract.inheritance)
        if contract.kind != "library" and not contract.natspec:
            file_metrics["missing_natspec"] += 1

    state_metrics, state_names = _parse_state_variables(doc, contracts, callables)
    for metric, count in state_metrics.items():
        file_metrics[metric] += count

    functions: list[FunctionResult] = []
    for span in callables:
        metrics, details = _function_metrics(doc, span, state_names, config)
        dimensions, contributions, points = _apply_scoring(metrics, config)
        reasons = _dominant_reasons(contributions)
        functions.append(
            FunctionResult(
                name=span.name,
                kind=span.kind,
                line_start=details["line_start"],
                line_end=details["line_end"],
                visibility=details["visibility"],
                mutability=details["mutability"],
                payable=details["payable"],
                modifiers=details["modifiers"],
                metrics=dict(sorted(metrics.items())),
                dimensions=dimensions,
                points=points,
                max_nesting=details["max_nesting"],
                natspec=details["natspec"],
                reasons=reasons,
            )
        )
        for metric, count in metrics.items():
            file_metrics[metric] += count

    thresholds = config["thresholds"]
    if doc.lines_code >= thresholds["file_very_large_code_lines"]:
        file_metrics["very_large_file"] += 1
    elif doc.lines_code >= thresholds["file_large_code_lines"]:
        file_metrics["large_file"] += 1
    comment_ratio = doc.lines_comment / max(1, doc.lines_code)
    if doc.lines_code >= 100 and comment_ratio < 0.05:
        file_metrics["comment_debt"] += 1

    dimensions, contributions, points = _apply_scoring(file_metrics, config)
    functions.sort(key=lambda item: (-item.points, item.line_start, item.name))
    folder = Path(doc.relative_path).parent.as_posix()
    if folder == ".":
        folder = "(root)"
    review_points = dimensions.get("reviewability", 0.0)
    reviewability = max(0, round(100 - min(100, review_points / max(1, doc.lines_code) * 10)))
    signals = {
        "reviewability_score": reviewability,
        "dominant_dimension": max(dimensions, key=dimensions.get) if dimensions else None,
        "top_drivers": _dominant_reasons(contributions),
        "comment_ratio_percent": round(comment_ratio * 100, 2),
    }
    return FileResult(
        path=doc.relative_path,
        folder=folder,
        lines_total=doc.lines_total,
        lines_code=doc.lines_code,
        lines_comment=doc.lines_comment,
        metrics=dict(sorted(file_metrics.items())),
        dimensions=dimensions,
        points=points,
        points_per_code_line=round(points / max(1, doc.lines_code), 2),
        functions=functions,
        contributions=contributions,
        explanation=_file_explanation(doc.relative_path, file_metrics, dimensions),
        signals=signals,
    )


def _aggregate_folders(files: list[FileResult]) -> list[FolderResult]:
    aggregates: dict[str, dict[str, Any]] = {}
    total_points = sum(item.points for item in files)
    for file in files:
        folder_path = Path(file.path).parent
        ancestors = [folder_path]
        ancestors.extend(folder_path.parents)
        for ancestor in ancestors:
            key = ancestor.as_posix()
            if key == ".":
                key = "(root)"
            bucket = aggregates.setdefault(
                key,
                {"files": set(), "lines": 0, "points": 0.0, "dimensions": defaultdict(float)},
            )
            bucket["files"].add(file.path)
            bucket["lines"] += file.lines_code
            bucket["points"] += file.points
            for dimension, points in file.dimensions.items():
                bucket["dimensions"][dimension] += points

    folders: list[FolderResult] = []
    for path, data in aggregates.items():
        dominant = max(data["dimensions"], key=data["dimensions"].get) if data["dimensions"] else "volume"
        share = data["points"] / max(1, total_points) * 100
        explanation = (
            f"Contains {len(data['files'])} scoped Solidity file(s) and {data['lines']} code line(s). "
            f"It contributes {share:.1f}% of measured effort; {dominant.replace('_', ' ')} is the largest dimension."
        )
        folders.append(
            FolderResult(
                path=path,
                file_count=len(data["files"]),
                lines_code=data["lines"],
                points=round(data["points"], 2),
                share_percent=round(share, 2),
                dimensions=dict(sorted(data["dimensions"].items())),
                explanation=explanation,
            )
        )
    return sorted(folders, key=lambda item: (item.path.count("/"), item.path))


def _level(days_high: float) -> str:
    if days_high <= 3:
        return "small"
    if days_high <= 10:
        return "medium"
    if days_high <= 25:
        return "large"
    return "extreme"


def _project_signals(
    files: list[FileResult], totals: dict[str, Any], dimensions: dict[str, float], config: dict[str, Any]
) -> dict[str, Any]:
    metrics = totals["metrics"]
    file_count = totals["files"]
    code_lines = totals["lines_code"]
    contracts = metrics.get("contract", 0) + metrics.get("abstract_contract", 0)
    abstraction_units = (
        metrics.get("interface", 0)
        + metrics.get("library", 0)
        + metrics.get("inheritance", 0)
        + metrics.get("using_directive", 0)
    )
    architecture_share = dimensions.get("architecture", 0) / max(1, totals["points"]) * 100
    fragmentation = file_count / max(1, code_lines / 1000)
    abstraction_density = abstraction_units / max(1, contracts)
    tiny_ratio = sum(1 for file in files if file.lines_code < 40) / max(1, file_count)
    overengineering = min(
        100,
        architecture_share * 0.7
        + max(0, fragmentation - 8) * 2
        + min(25, abstraction_density * 7)
        + tiny_ratio * 10,
    )
    over_label = "weak" if overengineering < 35 else "moderate" if overengineering < 60 else "strong"

    ranked = sorted(files, key=lambda item: -item.points)
    concentration_count = max(1, math.ceil(file_count * 0.10))
    concentration_share = (
        sum(item.points for item in ranked[:concentration_count]) / max(1, totals["points"]) * 100
    )
    if file_count < 5:
        concentration = "not meaningful"
    else:
        concentration = (
            "distributed"
            if concentration_share < 35
            else "concentrated"
            if concentration_share < 60
            else "critical hotspot"
        )
    import_density = metrics.get("import", 0) / max(1, file_count)
    inheritance_density = metrics.get("inheritance", 0) / max(1, contracts)
    coupling_score = min(100, import_density * 12 + inheritance_density * 20 + abstraction_density * 8)
    coupling = "isolated" if coupling_score < 25 else "connected" if coupling_score < 55 else "highly coupled"

    missing_docs = metrics.get("missing_natspec", 0)
    long_functions = metrics.get("long_function", 0) + metrics.get("very_long_function", 0)
    reviewability_score = max(
        0,
        round(100 - min(100, missing_docs * 1.5 + long_functions * 4 + dimensions.get("reviewability", 0) / max(1, code_lines))),
    )
    reviewability = "clear" if reviewability_score >= 75 else "mixed" if reviewability_score >= 45 else "difficult"
    concentration_component = concentration_share if file_count >= 5 else 25.0
    change_score = min(100, coupling_score * 0.55 + concentration_component * 0.45)
    change_risk = "localized" if change_score < 35 else "broad" if change_score < 65 else "systemic"

    return {
        "overengineering": {
            "label": over_label,
            "score_0_100": round(overengineering, 1),
            "reasons": [
                f"Architecture contributes {architecture_share:.1f}% of weighted effort.",
                f"Fragmentation is {fragmentation:.1f} files per 1,000 code lines.",
                f"Abstraction density is {abstraction_density:.2f} units per contract.",
                "This is a heuristic signal, not a claim that the architecture is unnecessary.",
            ],
        },
        "logic_concentration": {
            "label": concentration,
            "top_decile_files": concentration_count,
            "top_decile_share_percent": round(concentration_share, 1),
            "hotspots": [file.path for file in ranked[:5]],
        },
        "coupling": {
            "label": coupling,
            "score_0_100": round(coupling_score, 1),
            "imports_per_file": round(import_density, 2),
            "inheritance_edges_per_contract": round(inheritance_density, 2),
        },
        "reviewability": {
            "label": reviewability,
            "score_0_100": reviewability_score,
            "missing_natspec": missing_docs,
            "long_functions": long_functions,
        },
        "change_risk": {"label": change_risk, "score_0_100": round(change_score, 1)},
        "analysis_confidence": {
            "label": "medium",
            "reason": "Token- and brace-aware heuristic analysis; not compiler AST or formal verification.",
        },
    }


def analyze_project(
    target: str | Path,
    config_path: str | Path | None = None,
    *,
    source_dirs: list[str] | None = None,
    include_tests: bool | None = None,
    ref: str | None = None,
) -> ProjectReport:
    config = load_config(config_path)
    defaults = config["defaults"]
    selected_source_dirs = source_dirs if source_dirs is not None else list(defaults["source_dirs"])
    selected_include_tests = defaults["include_tests"] if include_tests is None else include_tests
    with acquire_target(target, ref=ref) as acquired:
        root, paths, warnings = discover_solidity_files(
            acquired.root,
            selected_source_dirs,
            list(defaults["exclude_dirs"]),
            list(defaults["exclude_globs"]),
            bool(selected_include_tests),
        )
        documents = [load_document(path, root) for path in paths]
        for document in documents:
            if document.masked.count("{") != document.masked.count("}"):
                warnings.append(
                    f"Unbalanced braces detected; parser confidence reduced for {document.relative_path}."
                )
        report_files = [_analyze_file(document, config) for document in documents]
        report_files.sort(key=lambda item: item.path)
        tree_hash = source_tree_hash(root, paths)
        origin = acquired.origin
        target_type = acquired.target_type
        commit = acquired.commit
        dirty = acquired.dirty

    total_metrics: defaultdict[str, float] = defaultdict(float)
    total_dimensions: defaultdict[str, float] = defaultdict(float)
    for file in report_files:
        for metric, count in file.metrics.items():
            total_metrics[metric] += count
        for dimension, points in file.dimensions.items():
            total_dimensions[dimension] += points
    total_points = round(sum(item.points for item in report_files), 2)
    lines_code = sum(item.lines_code for item in report_files)
    totals = {
        "files": len(report_files),
        "lines_total": sum(item.lines_total for item in report_files),
        "lines_code": lines_code,
        "lines_comment": sum(item.lines_comment for item in report_files),
        "points": total_points,
        "points_per_code_line": round(total_points / max(1, lines_code), 2),
        "metrics": dict(sorted(total_metrics.items())),
    }

    estimation = config["estimation"]
    base_days = total_points / estimation["points_per_auditor_day"]
    lower_days = max(estimation["minimum_days"], base_days * estimation["lower_multiplier"])
    upper_days = max(
        lower_days,
        base_days
        * estimation["upper_multiplier"]
        * (1 + estimation["contingency_percent"] / 100),
    )
    team_size = estimation["team_size"]
    estimates = {
        "audit_effort": _level(upper_days),
        "auditor_days": {
            "lower": round(lower_days, 1),
            "upper": round(upper_days, 1),
        },
        "calendar_days_at_team_size": {
            "team_size": team_size,
            "lower": round(lower_days / team_size, 1),
            "upper": round(upper_days / team_size, 1),
        },
        "price": {
            "currency": estimation["currency"],
            "daily_rate": estimation["daily_rate"],
            "lower": round(lower_days * estimation["daily_rate"], 2),
            "upper": round(upper_days * estimation["daily_rate"], 2),
        },
        "calibration": {
            "points_per_auditor_day": estimation["points_per_auditor_day"],
            "warning": "Commercial estimates require calibration against completed audits and actual scope constraints.",
        },
    }

    dimensions = dict(sorted((key, round(value, 2)) for key, value in total_dimensions.items()))
    signals = _project_signals(report_files, totals, dimensions, config)
    scope = {
        "source_dirs": selected_source_dirs,
        "include_tests": selected_include_tests,
        "exclude_dirs": list(defaults["exclude_dirs"]),
        "exclude_globs": list(defaults["exclude_globs"]),
        "files": [file.path for file in report_files],
        "target_type": target_type,
        "git_commit": commit,
        "git_dirty": dirty,
    }
    return ProjectReport(
        schema_version="1.0",
        tool_version=__version__,
        project_name=acquired.project_name,
        target=origin,
        generated_at=datetime.now(UTC).isoformat(),
        source_hash=tree_hash,
        profile_name=config["profile"]["name"],
        profile_version=str(config["profile"]["version"]),
        scope=scope,
        totals=totals,
        dimensions=dimensions,
        estimates=estimates,
        signals=signals,
        folders=_aggregate_folders(report_files),
        files=report_files,
        warnings=warnings,
        methodology={
            "basis": "Weighted source-structure metrics derived from the original Dissolvent scoring concept.",
            "solidity_grammar_reviewed_through": config["profile"].get("tested_solidity", "unknown"),
            "parser": "Comment/string masking, balanced delimiters, declaration spans, and deterministic token patterns.",
            "limitations": [
                "Not a Solidity compiler or semantic type checker.",
                "Does not identify vulnerabilities or prove correctness.",
                "High-level external-call and storage-write counts are conservative heuristics.",
                "Audit duration and price are configurable estimates, not quotations.",
            ],
        },
    )
