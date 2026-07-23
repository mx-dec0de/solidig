from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .version import __version__
from .analyzer import analyze_project
from .errors import SoliDigError
from .reporting import write_report_pack
from .security import validate_service_path, validate_service_target


class AnalyzeRequest(BaseModel):
    target: str = Field(description="Allowed local directory or enabled Git URL")
    config: str | None = None
    source_dirs: list[str] | None = None
    include_tests: bool | None = None
    ref: str | None = None


class ReportRequest(AnalyzeRequest):
    output: str = "solidig-runs"


def create_app() -> FastAPI:
    app = FastAPI(
        title="SoliDig API",
        version=__version__,
        description="Explainable Solidity audit-effort and complexity estimation.",
    )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "version": __version__}

    @app.post("/v1/analyze")
    def analyze(request: AnalyzeRequest) -> dict[str, Any]:
        try:
            validate_service_target(request.target)
            if request.config:
                validate_service_path(request.config)
            report = analyze_project(
                request.target,
                request.config,
                source_dirs=request.source_dirs,
                include_tests=request.include_tests,
                ref=request.ref,
            )
            return report.to_dict()
        except SoliDigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/v1/report")
    def report_pack(request: ReportRequest) -> dict[str, Any]:
        try:
            validate_service_target(request.target)
            validate_service_path(request.output)
            if request.config:
                validate_service_path(request.config)
            report = analyze_project(
                request.target,
                request.config,
                source_dirs=request.source_dirs,
                include_tests=request.include_tests,
                ref=request.ref,
            )
            run_dir = write_report_pack(report, request.output, request.config)
            return {"run_dir": str(run_dir), "summary": report.estimates, "signals": report.signals}
        except SoliDigError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_app()
