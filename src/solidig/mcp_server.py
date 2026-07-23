from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .analyzer import analyze_project
from .reporting import write_report_pack
from .security import validate_service_path, validate_service_target


def _load_report(path: str) -> dict[str, Any]:
    candidate = Path(path).expanduser().resolve()
    if candidate.is_dir():
        candidate = candidate / "report.json"
    return json.loads(candidate.read_text(encoding="utf-8"))


def run_mcp() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise SystemExit('MCP support is not installed. Run: pip install -e ".[mcp]"') from exc

    server = FastMCP("solidig")

    @server.tool()
    def analyze_solidity(
        target: str,
        config: str | None = None,
        source_dirs: list[str] | None = None,
        include_tests: bool | None = None,
        ref: str | None = None,
    ) -> dict[str, Any]:
        """Analyze an allowed Solidity project and return its complete structured report."""
        validate_service_target(target)
        if config:
            validate_service_path(config)
        return analyze_project(
            target,
            config,
            source_dirs=source_dirs,
            include_tests=include_tests,
            ref=ref,
        ).to_dict()

    @server.tool()
    def create_report_pack(
        target: str,
        output: str = "solidig-runs",
        config: str | None = None,
        source_dirs: list[str] | None = None,
        include_tests: bool | None = None,
        ref: str | None = None,
    ) -> dict[str, Any]:
        """Analyze an allowed project and create JSON, Markdown, PDF, config, and manifest artifacts."""
        validate_service_target(target)
        validate_service_path(output)
        if config:
            validate_service_path(config)
        report = analyze_project(
            target,
            config,
            source_dirs=source_dirs,
            include_tests=include_tests,
            ref=ref,
        )
        run_dir = write_report_pack(report, output, config)
        return {"run_dir": str(run_dir), "estimates": report.estimates, "signals": report.signals}

    @server.tool()
    def report_summary(report_path: str) -> dict[str, Any]:
        """Read a SoliDig report and return its summary, dimensions, estimates, and signals."""
        validate_service_path(report_path)
        report = _load_report(report_path)
        return {
            "project_name": report["project_name"],
            "totals": report["totals"],
            "dimensions": report["dimensions"],
            "estimates": report["estimates"],
            "signals": report["signals"],
        }

    @server.tool()
    def explain_file(report_path: str, file_path: str) -> dict[str, Any]:
        """Return the full explainable score record for one file in an existing report."""
        validate_service_path(report_path)
        report = _load_report(report_path)
        for item in report["files"]:
            if item["path"] == file_path:
                return item
        raise ValueError(f"File not present in report: {file_path}")

    server.run(transport="stdio")
