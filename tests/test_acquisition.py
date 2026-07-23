from pathlib import Path

import pytest

from solidig import acquisition
from solidig.errors import AnalysisError


def test_remote_clone_initializes_submodules_without_shell(monkeypatch, tmp_path: Path) -> None:
    calls: list[tuple[list[str], Path | None]] = []

    def fake_mkdtemp(prefix: str) -> str:
        path = tmp_path / prefix.rstrip("-")
        path.mkdir()
        return str(path)

    def fake_run(args: list[str], cwd: Path | None = None) -> str:
        calls.append((args, cwd))
        if args[0] == "clone":
            repository = Path(args[-1])
            repository.mkdir(parents=True)
            (repository / ".gitmodules").write_text(
                '[submodule "lib"]\n\tpath = lib\n\turl = https://github.com/example/lib.git\n'
            )
        return ""

    monkeypatch.setattr(acquisition.tempfile, "mkdtemp", fake_mkdtemp)
    monkeypatch.setattr(acquisition, "_run_git", fake_run)
    monkeypatch.setattr(acquisition, "_git_metadata", lambda root: ("abc123", False))

    with acquisition.acquire_target("https://github.com/example/project.git") as target:
        assert target.target_type == "git"
        assert target.project_name == "project"
        assert target.commit == "abc123"

    clone = calls[0][0]
    assert clone[:4] == ["clone", "--depth", "1", "--no-tags"]
    assert any(call[0][:4] == ["submodule", "update", "--init", "--recursive"] for call in calls)


def test_remote_clone_rejects_url_credentials() -> None:
    with pytest.raises(AnalysisError, match="Credential-bearing"):
        with acquisition.acquire_target("https://token@github.com/example/project.git"):
            pass
