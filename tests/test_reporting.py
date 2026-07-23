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
