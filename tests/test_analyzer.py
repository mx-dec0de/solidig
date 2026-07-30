from pathlib import Path

import pytest

from solidig.analyzer import analyze_project
from solidig.errors import AnalysisError

FIXTURE = Path(__file__).parent / "fixtures" / "sample"


def test_analyzer_finds_core_metrics() -> None:
    report = analyze_project(FIXTURE)
    metrics = report.totals["metrics"]
    assert report.totals["files"] == 2
    assert metrics["contract"] == 1
    assert metrics["interface"] == 1
    assert metrics["library"] == 1
    assert metrics["function"] >= 4
    assert metrics["mapping"] >= 1
    assert metrics["if"] == 1
    assert metrics["for"] == 2
    assert metrics["require"] == 2
    assert metrics["unchecked"] == 1
    assert report.totals["points"] > 0
    assert report.estimates["auditor_days"]["upper"] >= report.estimates["auditor_days"]["lower"]


def test_score_is_explainable() -> None:
    report = analyze_project(FIXTURE)
    vault = next(item for item in report.files if item.path.endswith("Vault.sol"))
    contribution_names = {item.metric for item in vault.contributions}
    assert "contract" in contribution_names
    assert "function" in contribution_names
    assert vault.signals["top_drivers"]
    assert all(item.weight >= 0 for item in vault.contributions)


def test_source_dir_cannot_escape_target(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "Escape.sol").write_text("pragma solidity ^0.8.20; contract Escape {}")
    with pytest.raises(AnalysisError, match="escapes target root"):
        analyze_project(project, source_dirs=["../outside"])


def test_modifiers_and_do_while_are_not_double_counted(tmp_path: Path) -> None:
    project = tmp_path / "modern"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "Modern.sol").write_text(
        """
        pragma solidity ^0.8.36;
        contract Modern {
            modifier onlyRole(bytes32 role) { _; }
            function run(bytes32 role) external onlyRole(role) {
                uint256 i;
                do { i++; } while (i < 2);
            }
        }
        """
    )
    report = analyze_project(project)
    function = next(item for item in report.files[0].functions if item.name == "run")
    assert function.metrics["modifier_use"] == 1
    assert function.modifiers == ["onlyRole"]
    assert function.metrics["do_while"] == 1
    assert function.metrics.get("while", 0) == 0


def test_modern_language_features_are_scored(tmp_path: Path) -> None:
    project = tmp_path / "modern"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "Modern.sol").write_text(
        """
        pragma solidity ^0.8.36;
        type Wad is uint256;
        using {add as +} for Wad global;
        contract Modern layout at 42 {
            uint256 transient scratch;
            function touch() external {
                assembly { let x := tload(0) }
                delete scratch;
            }
        }
        """
    )
    metrics = analyze_project(project).totals["metrics"]
    assert metrics["user_defined_value_type"] == 1
    assert metrics["using_directive"] == 1
    assert metrics["custom_storage_layout"] == 1
    assert metrics["transient"] == 1
    assert metrics["assembly"] == 1
    assert metrics["delete"] == 1


def test_dynamic_array_new_is_not_contract_deployment(tmp_path: Path) -> None:
    project = tmp_path / "allocation"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "Allocation.sol").write_text(
        """
        pragma solidity ^0.8.36;
        contract Child {}
        contract Allocation {
            function array(uint256 n) external pure returns (uint256[] memory) {
                return new uint256[](n);
            }
            function child() external returns (Child) {
                return new Child();
            }
        }
        """
    )
    report = analyze_project(project)
    assert report.totals["metrics"]["new_contract"] == 1

def test_recursion_ignores_member_calls_and_counts_direct_calls(
    tmp_path: Path,
) -> None:
    project = tmp_path / "recursion"
    source = project / "src"
    source.mkdir(parents=True)
    (source / "RecursionProbe.sol").write_text(
        """
        pragma solidity ^0.8.36;

        contract RecursionProbe {
            RecursionProbe other;

            function run() public {
                other . run();
            }

            function loop() public {
                loop();
            }
        }
        """
    )

    report = analyze_project(project)
    functions = {item.name: item for item in report.files[0].functions}

    assert functions["run"].metrics.get("recursion", 0) == 0
    assert functions["loop"].metrics["recursion"] == 1

