import json

from fastapi.testclient import TestClient

from ueos.api import create_app
from ueos.evaluators import template


def test_api_full_journey(tmp_path):
    with TestClient(create_app(tmp_path / "api.sqlite")) as c:
        assert c.get("/api/health").json()["version"] == "0.1.0"
        assert len(c.get("/api/evaluators").json()) == 13
        p = template("sphere")
        p.budget = 9
        assert c.post("/api/problems/validate", json=p.model_dump()).status_code == 200
        assert c.post("/api/problems", json=p.model_dump()).status_code == 201
        assert len(c.get("/api/problems").json()) == 1
        sid = c.post("/api/studies", json=p.model_dump()).json()["id"]
        assert c.post(f"/api/studies/{sid}/start").status_code == 200
        c.app.state.engine.wait(sid)
        assert c.get(f"/api/studies/{sid}").json()["calls"] == 9
        assert len(c.get(f"/api/studies/{sid}/evaluations").json()) == 9
        assert c.get(f"/api/studies/{sid}/pareto").json()
        assert c.get(f"/api/studies/{sid}/convergence").json()[-1]["best"] == 0
        export = c.get(f"/api/studies/{sid}/export?format=json")
        assert json.loads(export.text)["study"]["id"] == sid
        assert c.post(f"/api/studies/{sid}/analysis/sensitivity", json={"candidate_id": 0}).status_code == 200


def test_api_adversarial(tmp_path):
    with TestClient(create_app(tmp_path / "api.sqlite")) as c:
        assert c.get("/api/studies/missing").status_code == 404
        assert c.post("/api/studies", json={}).status_code == 422
        p = template("sphere").model_dump()
        p["evaluator"] = '__import__("os")'
        assert c.post("/api/studies", json=p).status_code == 400
        assert (
            c.post(
                "/api/studies",
                json=template("sphere").model_dump(),
                headers={"Origin": "https://evil.example"},
            ).status_code
            == 403
        )
        assert c.post("/api/studies", content="x" * 1_050_000).status_code == 413
        assert c.get("/api/health", headers={"host": "evil.example"}).status_code == 400
