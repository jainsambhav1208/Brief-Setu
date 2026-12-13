import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db(test_db)
    with TestClient(app) as c:
        yield c


def test_manual_flow_and_approval_gating(client: TestClient):
    orig = "Need a 5-page marketing website for Acme Corp. Budget is $3,000 and launch is May 15."
    res = client.post("/api/projects", json={"original_request": orig, "company_names": ["Acme Corp"]})
    assert res.status_code == 201
    proj = res.json()["project"]
    pid = proj["id"]
    assert proj["original_request"] == orig
    assert proj["brief_approved"] is False

    # Confirmed without exact quote must fail
    bad_brief = proj["brief"]
    bad_brief["budget"] = {"value": "$3,000", "status": "Confirmed", "quote": "Budget is $5,000"}
    res = client.put(f"/api/projects/{pid}/brief", json={"brief": bad_brief, "questions": []})
    assert res.status_code == 400

    # Confirmed with exact quote succeeds
    good_brief = proj["brief"]
    good_brief["title"] = {"value": "5-page Marketing Website", "status": "Confirmed", "quote": "5-page marketing website"}
    good_brief["budget"] = {"value": "$3,000", "status": "Confirmed", "quote": "Budget is $3,000"}
    good_brief["timeline"] = {"value": "May 15", "status": "Confirmed", "quote": "launch is May 15"}
    questions = [{"question": "What are the 5 pages?", "answer": "", "resolved": False}]
    res = client.put(f"/api/projects/{pid}/brief", json={"brief": good_brief, "questions": questions})
    assert res.status_code == 200
    assert res.json()["project"]["title"] == "5-page Marketing Website"

    # Approve brief
    res = client.post(f"/api/projects/{pid}/brief/approve")
    assert res.status_code == 200
    assert res.json()["project"]["brief_approved"] is True

    # Export before final approval is blocked (403)
    res = client.get(f"/api/projects/{pid}/final/export")
    assert res.status_code == 403

    # Save and approve sample test
    res = client.put(f"/api/projects/{pid}/test", json={"instructions": "Design 1 hero section wireframe."})
    assert res.status_code == 200
    res = client.post(f"/api/projects/{pid}/test/approve")
    assert res.status_code == 200
    assert res.json()["project"]["test_approved"] is True

    # Save and approve final message
    res = client.put(f"/api/projects/{pid}/final", json={"message": "Build a 5-page marketing website for [COMPANY_1]."})
    assert res.status_code == 200
    assert res.json()["project"]["final_approved"] is False

    res = client.post(f"/api/projects/{pid}/final/approve")
    assert res.status_code == 200
    assert res.json()["project"]["final_approved"] is True

    # Export now succeeds
    res = client.get(f"/api/projects/{pid}/final/export")
    assert res.status_code == 200
    assert "[COMPANY_1]" in res.json()["message"]

    res_dl = client.get(f"/api/projects/{pid}/final/export?download=true")
    assert res_dl.status_code == 200
    assert "attachment" in res_dl.headers["content-disposition"]

    # Editing brief resets brief, test, and final approvals
    good_brief["goal"] = {"value": "Increase signups", "status": "Unclear", "quote": ""}
    res = client.put(f"/api/projects/{pid}/brief", json={"brief": good_brief, "questions": questions})
    assert res.status_code == 200
    updated = res.json()["project"]
    assert updated["brief_approved"] is False
    assert updated["test_approved"] is False
    assert updated["final_approved"] is False

    # Export is blocked again
    assert client.get(f"/api/projects/{pid}/final/export").status_code == 403


def test_seed_samples(client: TestClient):
    res = client.post("/api/projects/seed-samples")
    assert res.status_code == 201
    assert len(res.json()["projects"]) == 2
    listed = client.get("/api/projects").json()["projects"]
    assert len(listed) == 2


def test_health_and_frontend_assets(client: TestClient):
    h = client.get("/api/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert "ai_configured" in body
    assert "model" in body

    assert client.get("/").status_code == 200
    logo = client.get("/logo.svg")
    assert logo.status_code == 200
    assert "svg" in logo.text
    logo_jpg = client.get("/logo.jpg")
    assert logo_jpg.status_code == 200
    assert logo_jpg.headers["content-type"].startswith("image/jpeg")
    assert client.get("/styles.css").status_code == 200
    assert client.get("/app.js").status_code == 200


def test_frontend_ids_wired():
    import re

    root = Path(__file__).resolve().parent.parent / "frontend"
    html = (root / "index.html").read_text(encoding="utf-8")
    js = (root / "app.js").read_text(encoding="utf-8")
    ids = sorted(set(re.findall(r'getElementById\(["\']([^"\']+)["\']\)', js)))
    missing = [elem_id for elem_id in ids if f'id="{elem_id}"' not in html]
    assert ids, "Expected DOM ID lookups in app.js"
    assert missing == [], f"Missing HTML IDs referenced in app.js: {missing}"
