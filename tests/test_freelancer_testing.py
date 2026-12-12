from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import ai, db
from backend.main import app


def test_freelancer_testing_flow_and_advisory_score(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "test_testing.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db(test_db)

    monkeypatch.setattr(
        ai,
        "draft_sample_test_with_ai",
        lambda brief, companies: "Build a 1-page wireframe for [COMPANY_1].",
    )
    monkeypatch.setattr(
        ai,
        "score_submission_with_ai",
        lambda test_inst, sub_content, companies: (8, "Clean layout, meets requirements."),
    )

    with TestClient(app) as client:
        pid = client.post(
            "/api/projects",
            json={"original_request": "Need a wireframe for Acme Corp.", "company_names": ["Acme Corp"]},
        ).json()["project"]["id"]

        # Cannot AI-draft sample test before brief approval
        assert client.post(f"/api/projects/{pid}/ai-test").status_code == 400

        client.post(f"/api/projects/{pid}/brief/approve")

        # AI draft sample test
        res = client.post(f"/api/projects/{pid}/ai-test")
        assert res.status_code == 200
        assert "[COMPANY_1]" in res.json()["project"]["test_instructions"]
        assert res.json()["project"]["test_approved"] is False

        # Approve test
        res = client.post(f"/api/projects/{pid}/test/approve")
        assert res.status_code == 200
        assert res.json()["project"]["test_approved"] is True

        # Add submission
        res = client.post(
            f"/api/projects/{pid}/submissions",
            json={"freelancer_name": "Freelancer A", "content": "Here is my Figma link and notes."},
        )
        assert res.status_code == 201
        sub = res.json()["project"]["submissions"][0]
        sid = sub["id"]
        assert sub["shortlisted"] is False

        # Advisory AI score does NOT auto-shortlist
        res = client.post(f"/api/projects/{pid}/submissions/{sid}/ai-score")
        assert res.status_code == 200
        scored_sub = res.json()["project"]["submissions"][0]
        assert scored_sub["ai_score"] == 8
        assert scored_sub["shortlisted"] is False

        # Human manually shortlists
        res = client.patch(
            f"/api/projects/{pid}/submissions/{sid}/shortlist",
            json={"shortlisted": True},
        )
        assert res.status_code == 200
        assert res.json()["project"]["submissions"][0]["shortlisted"] is True
