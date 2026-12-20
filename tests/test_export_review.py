import csv
import io

from fastapi.testclient import TestClient

from ueos.api import create_app
from ueos.contracts import Objective, Problem, Variable
from ueos.engine import Engine
from ueos.evaluators import REGISTRY, register, template


def test_csv_preserves_cross_group_identifier_collision(tmp_path):
    def factory():
        return Problem(
            evaluator="collision",
            variables=[Variable(id="x", lower=0, upper=2, initial=1)],
            objectives=[Objective(id="x")],
            budget=1,
        )

    if "collision" not in REGISTRY:
        register("collision", lambda x, c, m: ({"x": 7.0}, {}, {}), factory, "test")
    e = Engine(tmp_path / "csv.sqlite")
    sid = e.create(factory())["id"]
    e.run(sid)
    rows = list(csv.DictReader(io.StringIO(e.export(sid, "csv"))))
    assert rows[0]["variable:x"] == "1" and rows[0]["objective:x"] == "7.0"
    e.close()


def test_invalid_hypervolume_reference_returns_client_error(tmp_path):
    with TestClient(create_app(tmp_path / "api.sqlite")) as c:
        sid = c.post("/api/studies", json=template("convex").model_dump()).json()["id"]
        assert c.get(f"/api/studies/{sid}/hypervolume", params={"reference": "[{},4]"}).status_code == 400
        docs = c.get("/docs")
        assert docs.status_code == 200 and "cdn." not in docs.text
