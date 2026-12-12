import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from backend.config import DB_PATH
from backend.masking import mask_text
from backend.schemas import BriefContent


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def compute_status(row: Dict[str, Any]) -> str:
    if row["final_approved"]:
        return "Final Approved"
    if row["test_approved"]:
        return "Testing Approved"
    if row["brief_approved"]:
        return "Brief Approved"
    return "Draft"


@contextmanager
def get_conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    path = db_path or DB_PATH
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path: Optional[Path] = None) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT '',
                original_request TEXT NOT NULL,
                company_names TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'Draft',
                brief_json TEXT NOT NULL,
                brief_approved INTEGER NOT NULL DEFAULT 0,
                brief_approved_at TEXT,
                test_instructions TEXT NOT NULL DEFAULT '',
                test_approved INTEGER NOT NULL DEFAULT 0,
                test_approved_at TEXT,
                final_message TEXT NOT NULL DEFAULT '',
                final_approved INTEGER NOT NULL DEFAULT 0,
                final_approved_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS clarification_questions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                question TEXT NOT NULL,
                answer TEXT NOT NULL DEFAULT '',
                resolved INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS submissions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                freelancer_name TEXT NOT NULL,
                content TEXT NOT NULL,
                ai_score INTEGER,
                ai_notes TEXT NOT NULL DEFAULT '',
                shortlisted INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )


def serialize_project(
    row: sqlite3.Row,
    questions: List[sqlite3.Row],
    submissions: List[sqlite3.Row],
) -> Dict[str, Any]:
    data = dict(row)
    return {
        "id": data["id"],
        "title": data["title"] or f"Project #{data['id']}",
        "original_request": data["original_request"],
        "company_names": json.loads(data["company_names"]),
        "status": compute_status(data),
        "brief": json.loads(data["brief_json"]),
        "brief_approved": bool(data["brief_approved"]),
        "brief_approved_at": data["brief_approved_at"],
        "test_instructions": data["test_instructions"],
        "test_approved": bool(data["test_approved"]),
        "test_approved_at": data["test_approved_at"],
        "final_message": data["final_message"],
        "final_approved": bool(data["final_approved"]),
        "final_approved_at": data["final_approved_at"],
        "created_at": data["created_at"],
        "updated_at": data["updated_at"],
        "questions": [
            {
                "id": q["id"],
                "question": q["question"],
                "answer": q["answer"],
                "resolved": bool(q["resolved"]),
            }
            for q in questions
        ],
        "submissions": [
            {
                "id": s["id"],
                "freelancer_name": s["freelancer_name"],
                "content": s["content"],
                "ai_score": s["ai_score"],
                "ai_notes": s["ai_notes"],
                "shortlisted": bool(s["shortlisted"]),
                "created_at": s["created_at"],
            }
            for s in submissions
        ],
    }


def list_projects(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM projects ORDER BY updated_at DESC, id DESC"
        ).fetchall()
        result = []
        for row in rows:
            d = dict(row)
            q_count = conn.execute(
                "SELECT COUNT(*) FROM clarification_questions WHERE project_id = ? AND resolved = 0",
                (d["id"],),
            ).fetchone()[0]
            s_count = conn.execute(
                "SELECT COUNT(*) FROM submissions WHERE project_id = ?",
                (d["id"],),
            ).fetchone()[0]
            result.append(
                {
                    "id": d["id"],
                    "title": d["title"] or f"Project #{d['id']}",
                    "status": compute_status(d),
                    "brief_approved": bool(d["brief_approved"]),
                    "test_approved": bool(d["test_approved"]),
                    "final_approved": bool(d["final_approved"]),
                    "open_questions": q_count,
                    "submissions_count": s_count,
                    "created_at": d["created_at"],
                    "updated_at": d["updated_at"],
                }
            )
        return result


def create_project(
    original_request: str,
    company_names: List[str],
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    now = utc_now()
    default_brief = BriefContent().model_dump()
    first_line = original_request.strip().splitlines()[0][:60] if original_request.strip() else ""
    title = first_line or "Untitled Project"
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO projects (
                title, original_request, company_names, status, brief_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, 'Draft', ?, ?, ?)
            """,
            (
                title,
                original_request,
                json.dumps([c.strip() for c in company_names if c.strip()]),
                json.dumps(default_brief),
                now,
                now,
            ),
        )
        project_id = cur.lastrowid
    return get_project(project_id, db_path)  # type: ignore[return-value]


def get_project(project_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            return None
        questions = conn.execute(
            "SELECT * FROM clarification_questions WHERE project_id = ? ORDER BY id ASC",
            (project_id,),
        ).fetchall()
        submissions = conn.execute(
            "SELECT * FROM submissions WHERE project_id = ? ORDER BY id ASC",
            (project_id,),
        ).fetchall()
        return serialize_project(row, questions, submissions)


def delete_project(project_id: int, db_path: Optional[Path] = None) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return cur.rowcount > 0


def validate_confirmed_quotes(
    brief: BriefContent,
    original_request: str,
    company_names: Optional[List[str]] = None,
) -> List[str]:
    errors: List[str] = []
    masked_request = mask_text(original_request, company_names or [])
    data = brief.model_dump()
    for section, field in data.items():
        if field["status"] == "Confirmed":
            quote = field["quote"].strip()
            if not quote or (quote not in original_request and quote not in masked_request):
                errors.append(
                    f"Section '{section}' is Confirmed and requires an exact quote from the original request."
                )
    return errors


def update_brief(
    project_id: int,
    brief: BriefContent,
    questions: List[Dict[str, Any]],
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    now = utc_now()
    brief_dict = brief.model_dump()
    title_val = brief.title.value.strip()
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT id, title FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            return None
        new_title = title_val if title_val else row["title"]
        conn.execute(
            """
            UPDATE projects
            SET title = ?,
                brief_json = ?,
                brief_approved = 0,
                brief_approved_at = NULL,
                test_approved = 0,
                test_approved_at = NULL,
                final_approved = 0,
                final_approved_at = NULL,
                status = 'Draft',
                updated_at = ?
            WHERE id = ?
            """,
            (new_title, json.dumps(brief_dict), now, project_id),
        )
        conn.execute("DELETE FROM clarification_questions WHERE project_id = ?", (project_id,))
        for q in questions:
            q_text = (q.get("question") or "").strip()
            if not q_text:
                continue
            conn.execute(
                """
                INSERT INTO clarification_questions (project_id, question, answer, resolved)
                VALUES (?, ?, ?, ?)
                """,
                (
                    project_id,
                    q_text,
                    (q.get("answer") or "").strip(),
                    1 if q.get("resolved") else 0,
                ),
            )
    return get_project(project_id, db_path)


def approve_brief(project_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE projects
            SET brief_approved = 1,
                brief_approved_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (now, now, project_id),
        )
        if cur.rowcount == 0:
            return None
    return get_project(project_id, db_path)


def update_test(
    project_id: int,
    instructions: str,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE projects
            SET test_instructions = ?,
                test_approved = 0,
                test_approved_at = NULL,
                final_approved = 0,
                final_approved_at = NULL,
                updated_at = ?
            WHERE id = ?
            """,
            (instructions, now, project_id),
        )
        if cur.rowcount == 0:
            return None
    return get_project(project_id, db_path)


def approve_test(project_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE projects
            SET test_approved = 1,
                test_approved_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (now, now, project_id),
        )
        if cur.rowcount == 0:
            return None
    return get_project(project_id, db_path)


def add_submission(
    project_id: int,
    freelancer_name: str,
    content: str,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            return None
        conn.execute(
            """
            INSERT INTO submissions (project_id, freelancer_name, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (project_id, freelancer_name.strip(), content.strip(), now),
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
    return get_project(project_id, db_path)


def set_submission_shortlist(
    project_id: int,
    submission_id: int,
    shortlisted: bool,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE submissions
            SET shortlisted = ?
            WHERE id = ? AND project_id = ?
            """,
            (1 if shortlisted else 0, submission_id, project_id),
        )
        if cur.rowcount == 0:
            return None
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
    return get_project(project_id, db_path)


def set_submission_ai_score(
    project_id: int,
    submission_id: int,
    ai_score: int,
    ai_notes: str,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE submissions
            SET ai_score = ?, ai_notes = ?
            WHERE id = ? AND project_id = ?
            """,
            (ai_score, ai_notes, submission_id, project_id),
        )
        if cur.rowcount == 0:
            return None
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
    return get_project(project_id, db_path)


def update_final_message(
    project_id: int,
    message: str,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE projects
            SET final_message = ?,
                final_approved = 0,
                final_approved_at = NULL,
                updated_at = ?
            WHERE id = ?
            """,
            (message, now, project_id),
        )
        if cur.rowcount == 0:
            return None
    return get_project(project_id, db_path)


def approve_final_message(project_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    now = utc_now()
    with get_conn(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE projects
            SET final_approved = 1,
                final_approved_at = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (now, now, project_id),
        )
        if cur.rowcount == 0:
            return None
    return get_project(project_id, db_path)
