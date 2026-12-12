import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import ai, db
from backend.main import app
from backend.masking import mask_text


def test_masking_pii_and_company_names():
    raw = (
        "Contact Alice at alice@acmecorp.com or +1 (555) 234-5678. "
        "Acme Corp needs a redesign in 2026 for $3500."
    )
    masked = mask_text(raw, ["Acme Corp"])
    assert "alice@acmecorp.com" not in masked
    assert "[EMAIL_MASKED]" in masked
    assert "555" not in masked
    assert "[PHONE_MASKED]" in masked
    assert "Acme Corp" not in masked
    assert "[COMPANY_1]" in masked
    assert "2026" in masked
    assert "$3500" in masked


def test_ai_extraction_masks_before_call_retries_and_downgrades_unquoted():
    orig = "Email bob@northstar.io or call 9876543210. Northstar Retail needs a logo by June 1."
    seen_prompts = []
    calls = {"n": 0}

    def fake_transport(system_prompt: str, payload: dict) -> str:
        seen_prompts.append(payload["user_prompt"])
        calls["n"] += 1
        if calls["n"] == 1:
            return "not valid json"
        return json.dumps(
            {
                "brief": {
                    "title": {"value": "Logo Design", "status": "Confirmed", "quote": "needs a logo"},
                    "goal": {"value": "Rebrand", "status": "Confirmed", "quote": "fabricated quote not in text"},
                    "audience": {"value": "", "status": "Missing", "quote": ""},
                    "deliverables": {"value": "Logo", "status": "Confirmed", "quote": "needs a logo"},
                    "timeline": {"value": "June 1", "status": "Confirmed", "quote": "by June 1"},
                    "budget": {"value": "", "status": "Missing", "quote": ""},
                    "constraints": {"value": "", "status": "Missing", "quote": ""},
                },
                "questions": ["What file formats are needed?"],
            }
        )

    brief, questions = ai.extract_brief_with_ai(orig, ["Northstar Retail"], transport=fake_transport)
    assert calls["n"] == 2
    assert all("bob@northstar.io" not in p and "9876543210" not in p and "Northstar Retail" not in p for p in seen_prompts)
    assert brief.title.status == "Confirmed"
    # Fabricated quote must be downgraded to Unclear
    assert brief.goal.status == "Unclear"
    assert brief.goal.quote == ""
    assert questions == ["What file formats are needed?"]


def test_ai_extract_endpoint_fallback_when_unavailable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    test_db = tmp_path / "test_ai.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    db.init_db(test_db)
    monkeypatch.setattr(ai, "GEMINI_API_KEY", "")

    with TestClient(app) as client:
        res = client.post("/api/projects", json={"original_request": "Need a mobile app.", "company_names": []})
        pid = res.json()["project"]["id"]
        res_ai = client.post(f"/api/projects/{pid}/ai-extract")
        assert res_ai.status_code == 503
        assert "manual" in res_ai.json()["detail"].lower()
