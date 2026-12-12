import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import ai, db
from backend.main import app


def test_final_brief_ai_draft_and_export_masking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "test_final.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db(test_db)

    def fake_draft_final(brief, questions, company_names):
        return "Hello freelancer, build the site for [COMPANY_1]. Contact: [EMAIL_MASKED]"

    monkeypatch.setattr(ai, "draft_final_brief_with_ai", fake_draft_final)

    with TestClient(app) as client:
        orig = "Need a site for Acme Corp. Email ceo@acmecorp.com."
        pid = client.post(
            "/api/projects",
            json={"original_request": orig, "company_names": ["Acme Corp"]},
        ).json()["project"]["id"]

        # Cannot AI-draft final before brief approval
        assert client.post(f"/api/projects/{pid}/ai-final").status_code == 400

        # Approve brief
        client.post(f"/api/projects/{pid}/brief/approve")

        # AI draft final
        res = client.post(f"/api/projects/{pid}/ai-final")
        assert res.status_code == 200
        assert res.json()["project"]["final_approved"] is False

        # Export still blocked
        assert client.get(f"/api/projects/{pid}/final/export").status_code == 403

        # Even if agency manually puts an email/company in final message, export masks it
        client.put(
            f"/api/projects/{pid}/final",
            json={"message": "Build for Acme Corp, email ceo@acmecorp.com"},
        )
        client.post(f"/api/projects/{pid}/final/approve")
        exp = client.get(f"/api/projects/{pid}/final/export")
        assert exp.status_code == 200
        msg = exp.json()["message"]
        assert "Acme Corp" not in msg
        assert "ceo@acmecorp.com" not in msg
        assert "[COMPANY_1]" in msg
        assert "[EMAIL_MASKED]" in msg
