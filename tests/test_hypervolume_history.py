from fastapi.testclient import TestClient

from ueos.api import create_app
from ueos.evaluators import template


def test_hypervolume_history_explicit_reference(tmp_path):
    p = template("convex")
    p.budget = 15
    with TestClient(create_app(tmp_path / "hv.sqlite")) as c:
        sid = c.post("/api/studies", json=p.model_dump()).json()["id"]
        c.post(f"/api/studies/{sid}/start")
        c.app.state.engine.wait(sid)
        data = c.get(
            f"/api/studies/{sid}/hypervolume", params={"reference": "[30,50]", "history": "true"}
        ).json()
        assert data["reference_original"] == [30, 50]
        assert len(data["history"]) == 15
        assert data["history"][-1]["value"] == data["value"]
        assert all(
            a["value"] <= b["value"] for a, b in zip(data["history"], data["history"][1:], strict=False)
        )
