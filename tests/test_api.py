from pathlib import Path

from fastapi.testclient import TestClient

from solidig.api import create_app

FIXTURE = Path(__file__).parent / "fixtures" / "sample"


def test_api_analyze(monkeypatch) -> None:
    monkeypatch.setenv("SOLIDIG_ALLOWED_ROOTS", str(FIXTURE.parent))
    client = TestClient(create_app())
    response = client.post("/v1/analyze", json={"target": str(FIXTURE)})
    assert response.status_code == 200
    assert response.json()["totals"]["files"] == 2
