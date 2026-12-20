"""Run with python -I against a --target wheel installation."""

import sys
from pathlib import Path

target = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(target))
from fastapi.testclient import TestClient  # noqa: E402

import ueos  # noqa: E402
from ueos.api import create_app  # noqa: E402
from ueos.evaluators import template  # noqa: E402

assert Path(ueos.__file__).resolve().is_relative_to(target)
with TestClient(create_app(".ueos/package-smoke.sqlite")) as client:
    assert client.get("/").status_code == 200
    assert "UEOS" in client.get("/").text
    p = template("sphere")
    p.budget = 3
    s = client.post("/api/studies", json=p.model_dump()).json()
    client.post(f"/api/studies/{s['id']}/start")
    client.app.state.engine.wait(s["id"])
    assert client.get(f"/api/studies/{s['id']}").json()["calls"] == 3
    assert client.get(f"/api/studies/{s['id']}/export").status_code == 200
print(
    f"PASS: installed wheel {ueos.__version__}, packaged UI, API study, 3 calls, export; "
    f"import={ueos.__file__}"
)
