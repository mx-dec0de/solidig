import json
from pathlib import Path

from solidig.analyzer import analyze_project
from solidig.reporting import write_report_pack

FIXTURE = Path(__file__).parent / "fixtures" / "sample"


def test_report_pack_contains_publishable_artifacts(tmp_path: Path) -> None:
    report = analyze_project(FIXTURE)
    run_dir = write_report_pack(report, tmp_path)
    assert (run_dir / "report.json").is_file()
    assert (run_dir / "report.pdf").stat().st_size > 5_000
    assert (run_dir / "summary.md").is_file()
    assert (run_dir / "solidig.resolved.toml").is_file()
    manifest = json.loads((run_dir / "manifest.json").read_text())
    assert manifest["source_hash"] == report.source_hash

def test_long_function_names_use_wrapping_pdf_cells(tmp_path: Path) -> None:
    from reportlab.platypus import Paragraph, Table

    from solidig.reporting import _file_story, _styles

    project = tmp_path / "long-name"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "LongName.sol").write_text(
        """
        pragma solidity ^0.8.36;

        contract LongName {
            function getNextSqrtPriceFromAmount1RoundingDown()
                external
                pure
                returns (uint256)
            {
                return 1;
            }
        }
        """
    )

    report = analyze_project(project)
    story = _file_story(report.files[0], _styles(), 8)
    tables = [item for item in story if isinstance(item, Table)]
    function_table = next(
        table for table in tables if table._cellvalues[0][0] == "Function"
    )

    assert isinstance(function_table._cellvalues[1][0], Paragraph)

    run_dir = write_report_pack(report, tmp_path / "reports")
    assert (run_dir / "report.pdf").stat().st_size > 1_000

