from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import shutil
import sys
from pathlib import Path
from typing import Any

from .version import __version__
from .analyzer import analyze_project
from .config import (
    config_to_toml,
    get_config_value,
    load_config,
    set_config_value,
    write_default_config,
)
from .errors import SoliDigError
from .reporting import write_report_pack


def _json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False))


def _report_path(value: str) -> Path:
    path = Path(value).expanduser().resolve()
    return path / "report.json" if path.is_dir() else path


def _load_report(value: str) -> dict[str, Any]:
    path = _report_path(value)
    if not path.is_file():
        raise FileNotFoundError(f"Report not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _scan(args: argparse.Namespace) -> None:
    config = load_config(args.config)
    output = args.output or config["defaults"]["output_dir"]
    report = analyze_project(
        args.target,
        args.config,
        source_dirs=args.source_dir,
        include_tests=args.include_tests,
        ref=args.ref,
    )
    run_dir = write_report_pack(report, output, args.config)
    _json(
        {
            "run_dir": str(run_dir),
            "project": report.project_name,
            "files": report.totals["files"],
            "code_lines": report.totals["lines_code"],
            "complexity_points": report.totals["points"],
            "auditor_days": report.estimates["auditor_days"],
            "price": report.estimates["price"],
            "overengineering": report.signals["overengineering"],
            "artifacts": [
                str(path)
                for path in (run_dir / "report.pdf", run_dir / "report.json", run_dir / "summary.md")
                if path.exists()
            ],
        }
    )


def _inspect(args: argparse.Namespace) -> None:
    report = _load_report(args.report)
    _json(
        {
            "project_name": report["project_name"],
            "target": report["target"],
            "source_hash": report["source_hash"],
            "totals": report["totals"],
            "dimensions": report["dimensions"],
            "estimates": report["estimates"],
            "signals": report["signals"],
            "warnings": report["warnings"],
        }
    )


def _explain(args: argparse.Namespace) -> None:
    report = _load_report(args.report)
    for item in report["files"]:
        if item["path"] == args.file:
            _json(item)
            return
    raise FileNotFoundError(f"File not found in report: {args.file}")



def _parse_config_value(raw: str) -> Any:
    lowered = raw.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


def _config_command(args: argparse.Namespace) -> None:
    path = args.config or "solidig.toml"
    if args.config_action == "show":
        print(config_to_toml(load_config(path if Path(path).exists() else None)), end="")
    elif args.config_action == "get":
        value = get_config_value(load_config(path if Path(path).exists() else None), args.key)
        _json({"key": args.key, "value": value, "config": str(Path(path).resolve())})
    elif args.config_action == "set":
        output = set_config_value(path, args.key, _parse_config_value(args.value))
        _json({"config": str(output), "key": args.key, "value": get_config_value(load_config(output), args.key)})

def _doctor() -> None:
    modules = {
        "fastapi": importlib.util.find_spec("fastapi") is not None,
        "uvicorn": importlib.util.find_spec("uvicorn") is not None,
        "reportlab": importlib.util.find_spec("reportlab") is not None,
        "mcp_optional": importlib.util.find_spec("mcp") is not None,
    }
    _json(
        {
            "version": __version__,
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "git": shutil.which("git"),
            "modules": modules,
            "ready": all(modules[name] for name in ("fastapi", "uvicorn", "reportlab")),
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="solidig",
        description="Explainable Solidity audit-effort and complexity estimator",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="Write a complete editable solidig.toml")
    init.add_argument("path", nargs="?", default="solidig.toml")
    init.add_argument("--force", action="store_true")

    config = sub.add_parser("config", help="Show, read, or change resolved defaults")
    config_sub = config.add_subparsers(dest="config_action", required=True)
    config_show = config_sub.add_parser("show")
    config_show.add_argument("--config", "-c")
    config_get = config_sub.add_parser("get")
    config_get.add_argument("key")
    config_get.add_argument("--config", "-c")
    config_set = config_sub.add_parser("set")
    config_set.add_argument("key")
    config_set.add_argument("value")
    config_set.add_argument("--config", "-c")

    scan = sub.add_parser("scan", help="Analyze a local directory or Git repository URL")
    scan.add_argument("target")
    scan.add_argument("--output", "-o")
    scan.add_argument("--config", "-c")
    scan.add_argument("--source-dir", action="append", help="Repeat to select multiple source roots")
    scan.add_argument("--include-tests", action=argparse.BooleanOptionalAction, default=None)
    scan.add_argument("--ref", help="Git branch or tag for repository URLs")

    inspect = sub.add_parser("inspect", help="Print the summary of a report or run directory")
    inspect.add_argument("report")

    explain = sub.add_parser("explain", help="Print the complete score record for one file")
    explain.add_argument("report")
    explain.add_argument("file")

    api = sub.add_parser("api", help="Run the HTTP API")
    api.add_argument("--host", default="127.0.0.1")
    api.add_argument("--port", type=int, default=8765)

    sub.add_parser("mcp", help="Run the optional stdio MCP server")
    sub.add_parser("doctor", help="Check runtime dependencies")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "init":
            print(write_default_config(args.path, force=args.force))
        elif args.command == "config":
            _config_command(args)
        elif args.command == "scan":
            _scan(args)
        elif args.command == "inspect":
            _inspect(args)
        elif args.command == "explain":
            _explain(args)
        elif args.command == "doctor":
            _doctor()
        elif args.command == "api":
            import uvicorn

            uvicorn.run("solidig.api:app", host=args.host, port=args.port)
        elif args.command == "mcp":
            from .mcp_server import run_mcp

            run_mcp()
    except (SoliDigError, FileNotFoundError, ValueError) as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    main()
