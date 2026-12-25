import os
import uuid
from pathlib import Path

import pytest
import yaml

os.environ |= {"RUNNER_TOKEN": "t" * 40, "RUNNER_TICKET_KEY": "k" * 40, "RUNNER_ALLOWED_ORIGINS": "http://academy.test", "RUNNER_MAX_SESSIONS": "2"}
from fastapi.testclient import TestClient  # noqa: E402

from runner import main  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LABS = {l["slug"]: l for f in sorted((ROOT / "content/labs").glob("*.yaml")) for l in yaml.safe_load(f.read_text("utf-8"))["labs"]}


@pytest.fixture(scope="session")
def api():
    with TestClient(main.app, headers={"Authorization": "Bearer " + "t" * 40}) as c:
        yield c


@pytest.fixture
def session(api):
    ids = []

    def start(setup=""):
        sid = uuid.uuid4().hex
        r = api.post("/sessions", json={"id": sid, "setup": setup})
        assert r.status_code == 201, r.text
        ids.append(sid)
        return sid
    yield start
    for sid in ids:
        api.delete(f"/sessions/{sid}")
