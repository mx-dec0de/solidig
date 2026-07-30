from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .config import config_to_toml, load_config
from .models import FileResult, ProjectReport

ORANGE = colors.HexColor("#F59E0B")
INK = colors.HexColor("#111827")
SLATE = colors.HexColor("#475569")
LIGHT = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
RED = colors.HexColor("#B91C1C")


def _atomic_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(content)
        temporary = Path(handle.name)
    os.replace(temporary, path)


def _atomic_json(path: Path, payload: Any) -> None:
    _atomic_text(path, json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n")


def _format_number(value: float | int) -> str:
    if isinstance(value, float) and not value.is_integer():
        return f"{value:,.2f}"
    return f"{int(value):,}"


def _summary_markdown(report: ProjectReport) -> str:
    estimates = report.estimates
    signals = report.signals
    lines = [
        f"# SoliDig — {report.project_name}",
        "",
        "> Heuristic audit-effort and structural complexity estimate. This is not a security audit.",
        "",
        "## Executive summary",
        "",
        f"- Scope: **{report.totals['files']} files / {report.totals['lines_code']:,} code lines**",
        f"- Complexity: **{report.totals['points']:,.0f} points**",
        f"- Estimated effort: **{estimates['auditor_days']['lower']}–{estimates['auditor_days']['upper']} auditor-days**",
        f"- Estimated price: **{estimates['price']['currency']} {estimates['price']['lower']:,.0f}–{estimates['price']['upper']:,.0f}** at the configured rate",
        f"- Overengineering signal: **{signals['overengineering']['label']} ({signals['overengineering']['score_0_100']}/100)**",
        f"- Logic concentration: **{signals['logic_concentration']['label']}**",
        f"- Coupling: **{signals['coupling']['label']}**",
        f"- Reviewability: **{signals['reviewability']['label']} ({signals['reviewability']['score_0_100']}/100)**",
        "",
        "## Dimension breakdown",
        "",
        "| Dimension | Points | Share |",
        "|---|---:|---:|",
    ]
    total = max(1, report.totals["points"])
    for dimension, points in sorted(report.dimensions.items(), key=lambda item: -item[1]):
        lines.append(f"| {dimension.replace('_', ' ').title()} | {points:,.0f} | {points / total * 100:.1f}% |")
    lines.extend(["", "## Hotspots", ""])
    for file in sorted(report.files, key=lambda item: -item.points)[:10]:
        lines.append(f"- `{file.path}` — {file.points:,.0f} points; {file.signals['dominant_dimension']}")
    lines.extend(
        [
            "",
            "## Methodology warning",
            "",
            "The score is transparent and configurable, but the conversion to time and price must be calibrated against completed audits. Parser confidence is medium because the analyzer is token- and brace-aware rather than compiler-AST-backed.",
            "",
        ]
    )
    return "\n".join(lines)


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "Title",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=28,
            leading=32,
            textColor=INK,
            spaceAfter=10,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            parent=base["Normal"],
            fontSize=11,
            leading=16,
            textColor=SLATE,
            spaceAfter=14,
        ),
        "h1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=INK,
            spaceBefore=10,
            spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=17,
            textColor=INK,
            spaceBefore=8,
            spaceAfter=5,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=INK,
            alignment=TA_LEFT,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["BodyText"],
            fontName="Helvetica",
            fontSize=7.2,
            leading=9.5,
            textColor=SLATE,
        ),
        "disclaimer": ParagraphStyle(
            "Disclaimer",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=12,
            textColor=RED,
            backColor=colors.HexColor("#FEF2F2"),
            borderColor=colors.HexColor("#FCA5A5"),
            borderWidth=0.7,
            borderPadding=8,
            spaceAfter=10,
        ),
    }


def _table(data: list[list[Any]], widths: list[float] | None = None, header: bool = True) -> Table:
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    commands = [
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("LEADING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, LIGHT]),
    ]
    if header:
        commands.extend(
            [
                ("BACKGROUND", (0, 0), (-1, 0), INK),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ]
        )
    table.setStyle(TableStyle(commands))
    return table


def _p(value: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(str(value)).replace("\n", "<br/>"), style)


def _score_cards(report: ProjectReport, styles: dict[str, ParagraphStyle]) -> Table:
    e = report.estimates
    s = report.signals
    cells = [
        ("Complexity", f"{report.totals['points']:,.0f} points"),
        ("Audit effort", f"{e['auditor_days']['lower']}-{e['auditor_days']['upper']} days"),
        ("Price range", f"{e['price']['currency']} {e['price']['lower']:,.0f}-{e['price']['upper']:,.0f}"),
        ("Overengineering", f"{s['overengineering']['label']} · {s['overengineering']['score_0_100']}/100"),
        ("Reviewability", f"{s['reviewability']['label']} · {s['reviewability']['score_0_100']}/100"),
        ("Confidence", s["analysis_confidence"]["label"]),
    ]
    data: list[list[Any]] = []
    for index in range(0, len(cells), 3):
        row = []
        for label, value in cells[index : index + 3]:
            row.append(
                Paragraph(
                    f"<font size='7' color='#64748B'>{escape(label.upper())}</font><br/>"
                    f"<font size='12'><b>{escape(value)}</b></font>",
                    styles["body"],
                )
            )
        data.append(row)
    table = Table(data, colWidths=[55 * mm, 55 * mm, 55 * mm], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    return table


def _file_story(file: FileResult, styles: dict[str, ParagraphStyle], max_functions: int) -> list[Any]:
    story: list[Any] = [
        Paragraph(escape(file.path), styles["h2"]),
        Paragraph(escape(file.explanation), styles["body"]),
        Spacer(1, 3 * mm),
    ]
    summary_data = [
        ["Points", "Code lines", "Points/line", "Reviewability", "Dominant dimension"],
        [
            _format_number(file.points),
            _format_number(file.lines_code),
            _format_number(file.points_per_code_line),
            str(file.signals["reviewability_score"]),
            str(file.signals["dominant_dimension"] or "n/a").replace("_", " "),
        ],
    ]
    story.append(_table(summary_data, [28 * mm, 28 * mm, 30 * mm, 30 * mm, 49 * mm]))
    story.append(Spacer(1, 3 * mm))

    dimension_rows = [["Dimension", "Points", "Share"]]
    for dimension, points in sorted(file.dimensions.items(), key=lambda item: -item[1]):
        dimension_rows.append(
            [dimension.replace("_", " ").title(), _format_number(points), f"{points / max(1, file.points) * 100:.1f}%"]
        )
    story.append(_table(dimension_rows, [70 * mm, 40 * mm, 35 * mm]))
    story.append(Spacer(1, 3 * mm))

    driver_rows = [["Driver", "Count", "Weight", "Points", "Meaning"]]
    for item in sorted(file.contributions, key=lambda contribution: -contribution.points)[:12]:
        driver_rows.append(
            [
                item.metric.replace("_", " "),
                _format_number(item.count),
                _format_number(item.weight),
                _format_number(item.points),
                _p(item.explanation, styles["small"]),
            ]
        )
    story.append(_table(driver_rows, [31 * mm, 17 * mm, 17 * mm, 20 * mm, 80 * mm]))

    if file.functions:
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("Highest-effort functions", styles["small"]))
        function_rows = [["Function", "Lines", "Points", "Nesting", "Top drivers"]]
        for function in file.functions[:max_functions]:
            function_rows.append(
                [
                    _p(f"{function.kind} {function.name}", styles["small"]),
                    f"{function.line_start}-{function.line_end}",
                    _format_number(function.points),
                    str(function.max_nesting),
                    _p("; ".join(function.reasons[:3]), styles["small"]),
                ]
            )
        story.append(_table(function_rows, [40 * mm, 21 * mm, 20 * mm, 18 * mm, 66 * mm]))
    story.append(Spacer(1, 5 * mm))
    return story


def generate_pdf(report: ProjectReport, path: Path, config: dict[str, Any]) -> None:
    styles = _styles()
    document = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=17 * mm,
        bottomMargin=17 * mm,
        title=f"SoliDig report — {report.project_name}",
        author="SoliDig",
    )
    story: list[Any] = [
        Spacer(1, 10 * mm),
        Paragraph("SOLIDIG", ParagraphStyle("Brand", parent=styles["small"], textColor=ORANGE, fontName="Helvetica-Bold", fontSize=10, leading=12)),
        Paragraph(escape(report.project_name), styles["title"]),
        Paragraph(
            f"Explainable Solidity audit-effort estimate · profile {escape(report.profile_name)} {escape(report.profile_version)}<br/>"
            f"Source hash {escape(report.source_hash[:16])} · generated {escape(report.generated_at)}",
            styles["subtitle"],
        ),
        Paragraph(
            "This report estimates review effort from source structure. It is not a security audit, vulnerability assessment, certification, or commercial quotation. Findings must be validated by qualified auditors.",
            styles["disclaimer"],
        ),
        _score_cards(report, styles),
        Spacer(1, 7 * mm),
        Paragraph("What drives the estimate", styles["h1"]),
    ]

    dimension_rows = [["Dimension", "Points", "Share", "Interpretation"]]
    interpretations = {
        "volume": "Amount of code surface and declarations to review.",
        "control_flow": "Branches, loops, guards, recursion, and nested paths.",
        "state_data": "Persistent state and data-shape complexity.",
        "interaction": "External execution, value flow, ABI, deployment, and assembly.",
        "architecture": "Imports, inheritance, visibility, modifiers, and indirection.",
        "reviewability": "Documentation and size-related review friction.",
    }
    for dimension, points in sorted(report.dimensions.items(), key=lambda item: -item[1]):
        dimension_rows.append(
            [
                dimension.replace("_", " ").title(),
                _format_number(points),
                f"{points / max(1, report.totals['points']) * 100:.1f}%",
                _p(interpretations.get(dimension, "Measured review dimension."), styles["small"]),
            ]
        )
    story.append(_table(dimension_rows, [36 * mm, 25 * mm, 22 * mm, 82 * mm]))
    story.extend([Spacer(1, 5 * mm), Paragraph("Heuristic signals", styles["h1"])])

    signal_rows = [["Signal", "Assessment", "Evidence"]]
    for key in ("overengineering", "logic_concentration", "coupling", "reviewability", "change_risk"):
        signal = report.signals[key]
        if key == "overengineering":
            evidence = " ".join(signal["reasons"])
        elif key == "logic_concentration":
            evidence = (
                f"Top {signal['top_decile_files']} file(s) contribute "
                f"{signal['top_decile_share_percent']}% of measured effort."
            )
        elif key == "coupling":
            evidence = (
                f"Score {signal['score_0_100']}/100; {signal['imports_per_file']} imports/file; "
                f"{signal['inheritance_edges_per_contract']} inheritance edges/contract."
            )
        elif key == "reviewability":
            evidence = (
                f"Score {signal['score_0_100']}/100; {signal['missing_natspec']} missing NatSpec "
                f"surfaces; {signal['long_functions']} long functions."
            )
        else:
            evidence = f"Combined coupling and concentration score: {signal['score_0_100']}/100."
        signal_rows.append(
            [key.replace("_", " ").title(), str(signal["label"]), _p(evidence, styles["small"])]
        )
    story.append(_table(signal_rows, [35 * mm, 30 * mm, 100 * mm]))

    story.extend([PageBreak(), Paragraph("Scope and folder map", styles["h1"])])
    story.append(
        Paragraph(
            f"{report.totals['files']} Solidity files and {report.totals['lines_code']:,} code lines were included. "
            f"Tests included: {report.scope['include_tests']}. Exclusions are recorded in report.json and the resolved configuration.",
            styles["body"],
        )
    )
    story.append(Spacer(1, 4 * mm))
    folder_rows = [["Folder", "Files", "Code lines", "Points", "Share", "Explanation"]]
    for folder in report.folders:
        folder_rows.append(
            [
                folder.path,
                str(folder.file_count),
                _format_number(folder.lines_code),
                _format_number(folder.points),
                f"{folder.share_percent:.1f}%",
                _p(folder.explanation, styles["small"]),
            ]
        )
    story.append(_table(folder_rows, [34 * mm, 13 * mm, 21 * mm, 20 * mm, 16 * mm, 61 * mm]))

    story.extend([PageBreak(), Paragraph("File-by-file review map", styles["h1"])])
    story.append(
        Paragraph(
            "Every scoped file is described below. Function tables are ranked by estimated review effort; the complete function and metric data remains available in report.json.",
            styles["body"],
        )
    )
    story.append(Spacer(1, 4 * mm))
    max_functions = int(config["defaults"]["max_functions_per_file_in_pdf"])
    for file in sorted(report.files, key=lambda item: (-item.points, item.path)):
        story.extend(_file_story(file, styles, max_functions))

    story.extend([PageBreak(), Paragraph("Methodology and configuration", styles["h1"])])
    story.append(_p(report.methodology["basis"], styles["body"]))
    story.append(Spacer(1, 3 * mm))
    for limitation in report.methodology["limitations"]:
        story.append(Paragraph(f"• {escape(limitation)}", styles["body"]))
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Weight profile", styles["h2"]))
    weight_rows = [["Dimension", "Metric", "Weight"]]
    for dimension, metrics in config["weights"].items():
        for metric, weight in sorted(metrics.items()):
            weight_rows.append([dimension.replace("_", " "), metric.replace("_", " "), _format_number(weight)])
    story.append(_table(weight_rows, [48 * mm, 82 * mm, 35 * mm]))

    def footer(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.line(18 * mm, 12 * mm, 192 * mm, 12 * mm)
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(SLATE)
        canvas.drawString(18 * mm, 8 * mm, f"SoliDig · {report.project_name} · not a security audit")
        canvas.drawRightString(192 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=footer, onLaterPages=footer)


def write_report_pack(
    report: ProjectReport,
    output_root: str | Path,
    config_path: str | Path | None = None,
) -> Path:
    config = load_config(config_path)
    timestamp = datetime.fromisoformat(report.generated_at).strftime("%Y%m%dT%H%M%SZ")
    base = Path(output_root).expanduser().resolve() / f"{timestamp}-{report.source_hash[:8]}"
    run_dir = base
    suffix = 2
    while run_dir.exists():
        run_dir = Path(f"{base}-{suffix}")
        suffix += 1
    run_dir.mkdir(parents=True, exist_ok=False)

    artifacts = ["report.json", "solidig.resolved.toml", "manifest.json"]
    _atomic_json(run_dir / "report.json", report.to_dict())
    if config["defaults"]["generate_markdown"]:
        _atomic_text(run_dir / "summary.md", _summary_markdown(report))
        artifacts.append("summary.md")
    _atomic_text(run_dir / "solidig.resolved.toml", config_to_toml(config))
    if config["defaults"]["generate_pdf"]:
        generate_pdf(report, run_dir / "report.pdf", config)
        artifacts.append("report.pdf")
    _atomic_json(
        run_dir / "manifest.json",
        {
            "tool": "solidig",
            "tool_version": report.tool_version,
            "schema_version": report.schema_version,
            "project": report.project_name,
            "target": report.target,
            "generated_at": report.generated_at,
            "source_hash": report.source_hash,
            "profile": {"name": report.profile_name, "version": report.profile_version},
            "artifacts": sorted(artifacts),
        },
    )
    return run_dir
