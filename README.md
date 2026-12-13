<div align="center">
  <img src="frontend/logo.jpg" alt="Brief Setu Logo" width="240" height="160" />
  <h1>Brief Setu</h1>
  <p><strong>AI drafts. Humans decide.</strong></p>
  <p>Turn messy, unstructured client requests into clear, agency-approved briefs for freelancers.</p>
  <p>
    <code>FastAPI</code> · <code>SQLite</code> · <code>Vanilla HTML/CSS/JS</code> · <code>Gemini API (Free Tier)</code>
  </p>
  <p>
    <strong>Live Demo:</strong> <a href="https://brief-setu.onrender.com">https://brief-setu.onrender.com</a>
  </p>
</div>

---

## Why Brief Setu?

Client requests arrive as scattered chats, emails, and voice notes with missing budgets, vague timelines, and unstated constraints. Forwarding them directly to freelancers leads to rework and disputes.

**Brief Setu** bridges the gap between agency intake and freelancer execution — AI drafts the structure, while **humans verify quotes, run sample tests, shortlist candidates, and approve every export**.

---

## Quickstart for Judges

> **Live hosted demo:** **[https://brief-setu.onrender.com](https://brief-setu.onrender.com)** *(hosted on Render free tier — first load may take ~30 seconds to wake up)*.
>
> **Local evaluation:** Works **with or without** a Gemini API key. If no key is set, the app runs in **Manual Mode** with the full approval, masking, testing, and export pipeline intact.

### 1. Prerequisites
- **Python 3.11+** (tested on Python 3.15)
- Optional: Free **Gemini API key** from [Google AI Studio](https://aistudio.google.com/apikey)

### 2. Install & Configure

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Open `.env` and add your Gemini key *(optional — leave as-is to test Manual Mode)*:
```env
GEMINI_API_KEY=your_real_gemini_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
```
*(If your key/region does not yet have `gemini-3.5-flash-lite`, set `GEMINI_MODEL=gemini-2.5-flash-lite` or `gemini-2.5-flash`.)*

### 3. Run the App

**Windows (PowerShell):**
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

**macOS / Linux:**
```bash
uvicorn backend.main:app --reload
```

Open **[http://127.0.0.1:8000](http://127.0.0.1:8000)** in your browser.
Check the top-right status pill: it displays **`AI Ready · gemini-3.5-flash-lite`** when `.env` is configured, or **`Manual Mode (No API Key)`** otherwise.

### 4. Run Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
*(Covers manual flow, exact-quote enforcement, approval gating, edit-resets-approval cascades, PII/company masking, JSON retry + unquoted downgrade, advisory-only scoring, and sample seeding.)*

---

## 60-Second Judge Walkthrough

1. **Landing Page (`/`)** — Click **`Try sample projects`** (loads safe dummy client requests) or **`Start a brief →`** to paste your own.
2. **Client Request Input** — Paste an unstructured request and optional company names to mask. The original request is saved read-only.
3. **Brief Editor** — Click **`Draft with AI`** (or edit manually). Inspect `Confirmed` / `Unclear` / `Missing` badges, verify exact quotes, review clarification questions, and click **`Approve Brief`**.
4. **Freelancer Testing** — Click **`Draft Test with AI`** (or write your own), approve the test, paste freelancer submissions, optionally click **`AI Score (Advisory)`**, and shortlist manually.
5. **Final Brief & Export** — Click **`Draft Final Message with AI`**, review the masked message, click **`Approve Final Brief`**, then **`Copy Approved Brief`** or **`Download .txt`**.
   - *Try editing the brief after approving:* all downstream approvals reset automatically and export is blocked (`403`) until re-approved.

---

## Product Rules (Enforced in Backend)

| Rule | How It's Enforced |
|---|---|
| **Never invent details** | `Confirmed` requires an exact verbatim substring quote from the request; unquoted AI claims are downgraded to `Unclear` (`400` on invalid manual save). |
| **Approval-gated export** | `/api/projects/{id}/final/export` returns `403 Forbidden` unless `final_approved` is `true`. |
| **Edits reset approval** | Updating the brief resets brief, test, and final approvals; updating the test resets test and final approvals; updating the final message resets final approval. |
| **Mask sensitive data** | Emails (`[EMAIL_MASKED]`), phone numbers (`[PHONE_MASKED]`), and listed company names (`[COMPANY_N]`) are masked before Gemini calls and in freelancer-facing exports. |
| **Untrusted input safety** | Client requests and submissions are XML-fenced in prompts as untrusted data and rendered in the UI with `textContent` (no raw HTML injection). |
| **Advisory AI only** | AI scores (`1–10`) never auto-shortlist candidates; the agency always decides. |
| **Resilient AI + Fallback** | Gemini is called only from `backend/ai.py`, validated with Pydantic, retried once on invalid JSON, and falls back cleanly to manual entry if unavailable. |

---

## Project Structure

```text
├── backend/
│   ├── ai.py          # Backend-only Gemini client, Pydantic validation, retry, quote grounding
│   ├── config.py      # .env loader (GEMINI_API_KEY, GEMINI_MODEL)
│   ├── db.py          # SQLite schema, CRUD, approval cascades, quote checks
│   ├── main.py        # FastAPI routes, export gating, static asset serving
│   ├── masking.py     # Email, phone, and company-name masking
│   └── schemas.py     # Pydantic models & validators
├── frontend/
│   ├── logo.jpg       # Universal Brief Setu logo (1024x682, navbar, footer, README)
│   ├── logo.svg       # Favicon mark
│   ├── index.html     # Landing page + 5-step agency workspace
│   ├── styles.css     # Deep teal (#0F5C5E), orange (#F28C28), pale blue (#EAF4FB) UI
│   └── app.js         # Safe DOM rendering & API client
├── tests/             # Pytest suite for rules, masking, AI retry, and gating
├── .env.example
└── requirements.txt
```

---

## Team

| Member | Role |
|---|---|
| **Aryan** | Backend |
| **Sambhav** | Frontend & Design |
| **Dhairya Sharma** | Frontend, AI Integration & Presentation |
| **Abhinav** | Research, Content & Testing |

---

## Out of Scope (MVP)
Login/auth, multi-tenant roles, freelancer marketplace/community, payments, subscriptions, real-time chat, and email sending.
