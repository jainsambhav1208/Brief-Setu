from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from backend import ai, config, db
from backend.masking import mask_text
from backend.schemas import (
    BriefContent,
    BriefUpdate,
    FinalBriefUpdate,
    ProjectCreate,
    SampleTestUpdate,
    SubmissionCreate,
    SubmissionShortlistUpdate,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Brief Setu", version="0.1.0", lifespan=lifespan)


@app.get("/api/health")
def health() -> Dict[str, Any]:
    key = config.GEMINI_API_KEY
    ai_configured = bool(key and key != "your_gemini_api_key_here")
    return {
        "status": "ok",
        "ai_configured": ai_configured,
        "model": config.GEMINI_MODEL,
    }


@app.get("/api/projects")
def list_projects() -> Dict[str, Any]:
    return {"projects": db.list_projects()}


@app.post("/api/projects", status_code=201)
def create_project(payload: ProjectCreate) -> Dict[str, Any]:
    project = db.create_project(payload.original_request, payload.company_names)
    return {"project": project}


@app.post("/api/projects/seed-samples", status_code=201)
def seed_samples() -> Dict[str, Any]:
    samples = [
        (
            "Hi! We at Northstar Coffee need a 5-page responsive website before June 15. "
            "Main goal is to showcase our seasonal blends and wholesale inquiry form. "
            "Budget is around $2,500. Contact Maya at maya@northstar-dummy.test or +1-555-019-2834.",
            ["Northstar Coffee"],
        ),
        (
            "Looking for a mobile app onboarding flow (3-4 screens) for GreenLeaf Fitness. "
            "Target audience: busy professionals. Must use dark green & cream palette. "
            "Timeline and exact budget are still open to your quote.",
            ["GreenLeaf Fitness"],
        ),
    ]
    created = [db.create_project(req, cos) for req, cos in samples]
    return {"projects": created}


@app.get("/api/projects/{project_id}")
def get_project(project_id: int) -> Dict[str, Any]:
    project = db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": project}


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: int) -> Dict[str, bool]:
    if not db.delete_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True}


@app.put("/api/projects/{project_id}/brief")
def update_brief(project_id: int, payload: BriefUpdate) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    errors = db.validate_confirmed_quotes(
        payload.brief, existing["original_request"], existing["company_names"]
    )
    if errors:
        raise HTTPException(status_code=400, detail=" ".join(errors))
    project = db.update_brief(
        project_id,
        payload.brief,
        [q.model_dump() for q in payload.questions],
    )
    return {"project": project}


@app.post("/api/projects/{project_id}/ai-extract")
def ai_extract_brief(project_id: int) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    try:
        brief, questions = ai.extract_brief_with_ai(
            existing["original_request"], existing["company_names"]
        )
    except ai.AIUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"{exc} You can still fill in and approve the brief manually.",
        ) from exc
    q_dicts = [{"question": q, "answer": "", "resolved": False} for q in questions]
    project = db.update_brief(project_id, brief, q_dicts)
    return {"project": project}


@app.post("/api/projects/{project_id}/brief/approve")
def approve_brief(project_id: int) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    brief = BriefContent(**existing["brief"])
    errors = db.validate_confirmed_quotes(
        brief, existing["original_request"], existing["company_names"]
    )
    if errors:
        raise HTTPException(status_code=400, detail=" ".join(errors))
    project = db.approve_brief(project_id)
    return {"project": project}


@app.post("/api/projects/{project_id}/ai-test")
def ai_draft_test(project_id: int) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    if not existing["brief_approved"]:
        raise HTTPException(status_code=400, detail="Approve the project brief before drafting a sample test.")
    try:
        instructions = ai.draft_sample_test_with_ai(
            existing["brief"], existing["company_names"]
        )
    except ai.AIUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"{exc} You can write and approve the sample test manually.",
        ) from exc
    project = db.update_test(project_id, instructions)
    return {"project": project}


@app.put("/api/projects/{project_id}/test")
def update_test(project_id: int, payload: SampleTestUpdate) -> Dict[str, Any]:
    project = db.update_test(project_id, payload.instructions)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": project}


@app.post("/api/projects/{project_id}/test/approve")
def approve_test(project_id: int) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    if not existing["brief_approved"]:
        raise HTTPException(status_code=400, detail="Approve the project brief before approving the sample test.")
    if not existing["test_instructions"].strip():
        raise HTTPException(status_code=400, detail="Sample test instructions cannot be empty.")
    project = db.approve_test(project_id)
    return {"project": project}


@app.post("/api/projects/{project_id}/submissions", status_code=201)
def create_submission(project_id: int, payload: SubmissionCreate) -> Dict[str, Any]:
    project = db.add_submission(project_id, payload.freelancer_name, payload.content)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": project}


@app.patch("/api/projects/{project_id}/submissions/{submission_id}/shortlist")
def toggle_shortlist(
    project_id: int, submission_id: int, payload: SubmissionShortlistUpdate
) -> Dict[str, Any]:
    project = db.set_submission_shortlist(project_id, submission_id, payload.shortlisted)
    if not project:
        raise HTTPException(status_code=404, detail="Submission not found")
    return {"project": project}


@app.post("/api/projects/{project_id}/submissions/{submission_id}/ai-score")
def ai_score_submission(project_id: int, submission_id: int) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    sub = next((s for s in existing["submissions"] if s["id"] == submission_id), None)
    if not sub:
        raise HTTPException(status_code=404, detail="Submission not found")
    try:
        score, notes = ai.score_submission_with_ai(
            existing["test_instructions"], sub["content"], existing["company_names"]
        )
    except ai.AIUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"{exc} Review and shortlist manually.",
        ) from exc
    project = db.set_submission_ai_score(project_id, submission_id, score, notes)
    return {"project": project}


@app.post("/api/projects/{project_id}/ai-final")
def ai_draft_final(project_id: int) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    if not existing["brief_approved"]:
        raise HTTPException(status_code=400, detail="Approve the project brief before drafting the final message.")
    try:
        message = ai.draft_final_brief_with_ai(
            existing["brief"], existing["questions"], existing["company_names"]
        )
    except ai.AIUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"{exc} You can write and approve the final message manually.",
        ) from exc
    project = db.update_final_message(project_id, message)
    return {"project": project}


@app.put("/api/projects/{project_id}/final")
def update_final(project_id: int, payload: FinalBriefUpdate) -> Dict[str, Any]:
    project = db.update_final_message(project_id, payload.message)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"project": project}


@app.post("/api/projects/{project_id}/final/approve")
def approve_final(project_id: int) -> Dict[str, Any]:
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    if not existing["brief_approved"]:
        raise HTTPException(status_code=400, detail="Approve the project brief before approving the final message.")
    if not existing["final_message"].strip():
        raise HTTPException(status_code=400, detail="Final freelancer message cannot be empty.")
    project = db.approve_final_message(project_id)
    return {"project": project}


@app.get("/api/projects/{project_id}/final/export")
def export_final(project_id: int, download: bool = False):
    existing = db.get_project(project_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    if not existing["final_approved"]:
        raise HTTPException(status_code=403, detail="Final message must be approved before copying or exporting.")
    content = mask_text(existing["final_message"], existing["company_names"])
    if download:
        filename = f"brief-setu-project-{project_id}.txt"
        return PlainTextResponse(
            content,
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    return {"message": content, "approved_at": existing["final_approved_at"]}


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(str(index_file))


@app.get("/styles.css")
def serve_styles():
    css_file = FRONTEND_DIR / "styles.css"
    if not css_file.exists():
        raise HTTPException(status_code=404, detail="Styles not found")
    return FileResponse(str(css_file), media_type="text/css")


@app.get("/app.js")
def serve_app_js():
    js_file = FRONTEND_DIR / "app.js"
    if not js_file.exists():
        raise HTTPException(status_code=404, detail="Script not found")
    return FileResponse(str(js_file), media_type="text/javascript")


@app.get("/logo.svg")
def serve_logo():
    logo_file = FRONTEND_DIR / "logo.svg"
    if not logo_file.exists():
        raise HTTPException(status_code=404, detail="Logo not found")
    return FileResponse(str(logo_file), media_type="image/svg+xml")


@app.get("/logo.jpg")
def serve_logo_jpg():
    logo_file = FRONTEND_DIR / "logo.jpg"
    if not logo_file.exists():
        raise HTTPException(status_code=404, detail="Logo not found")
    return FileResponse(str(logo_file), media_type="image/jpeg")
