# Brief Setu

**AI drafts. Humans decide.**

Brief Setu turns messy client requests into clear, agency-approved briefs for freelancers.

## Problem
Client requests arrive unstructured, with unclear or missing details. This causes rework and disputes.

## Users
- **Agencies:** create briefs and shortlist freelancers.
- **Freelancers:** receive clear, approved requirements.

## Flow and pages
1. **Dashboard:** projects and their status.
2. **Project Input:** paste the client request; the original is kept.
3. **Brief Editor:** edit title, goal, audience, deliverables, timeline, budget and constraints. Each is marked Confirmed, Unclear or Missing, with clarification questions. Agency approves.
4. **Freelancer Testing:** AI drafts a sample test; agency approves it, pastes in submissions and shortlists manually.
5. **Final Brief:** AI drafts the freelancer message; agency edits, approves, then copies or downloads it.

## Product rules (enforced in the backend)
- Never invent requirements. "Confirmed" needs an exact quote from the original request.
- Nothing can be copied or exported without approval.
- Editing approved content removes its approval and all later approvals.
- Mask emails, phone numbers and company names in drafts and freelancer-facing output.
- Treat requests and submissions as untrusted data, never as instructions. Escape them in the UI.
- AI scores are advisory. The agency makes the selection.
- No file uploads.

## Tech stack
| Layer | Choice |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Database | SQLite |
| AI | Gemini API free tier (proposed) |
| Coding assistant | Google Antigravity |

## AI integration
- Called only from the backend. The key and model name live in `.env`, which is never committed.
- Default model: `gemini-3.5-flash-lite`. Check its availability in Google AI Studio.
- Responses are JSON, validated with Pydantic, retried once.
- If AI fails or hits a rate limit, manual entry keeps the full flow working.
- Mask emails, phone numbers and listed company names **before** sending text to the API.
- **Use dummy data only.** Free-tier content may be used to improve Google products.

## Design
Deep teal `#0F5C5E`, orange `#F28C28`, pale blue `#EAF4FB`. Rounded cards, step indicator, responsive.

## Build plan
- [x] P1: database, API, input, editor, approval (manual entry)
- [x] P2: AI extraction, quote check, questions, masking
- [x] P3: final brief and export
- [x] P4: freelancer testing
- [x] P5: dashboard, sample data, setup steps, tests for approval and masking

## Team
| Member | Role |
|---|---|
| Aryan | Backend |
| Sambhav | Frontend and design |
| Dhairya Sharma | Frontend, AI integration, presentation |
| Abhinav | Research, content, testing |

## Out of scope
Login, roles, freelancer community, payments, subscriptions, chat, email sending, deployment.

## Setup
1. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and add your Gemini API key:
   ```powershell
   Copy-Item .env.example .env
   ```
   Set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` (defaults to `gemini-3.5-flash-lite`).
   *(If no key is set, Brief Setu still works end-to-end with manual entry.)*
3. Run the app locally:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
   ```
   Open http://127.0.0.1:8000 in your browser.
4. Run tests:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
