import json
from pathlib import Path

from solidig.cli import main

FIXTURE = Path(__file__).parent / "fixtures" / "sample"


def test_cli_scan(monkeypatch, capsys, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "sys.argv",
        ["solidig", "scan", str(FIXTURE), "--output", str(tmp_path)],
    )
    main()
    payload = json.loads(capsys.readouterr().out)
    assert payload["files"] == 2
    assert Path(payload["run_dir"]).is_dir()
