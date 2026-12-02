# Intervue — AI Interview Assistant

A local-first student project with a Python/FastAPI backend, a **SQLite database (9 normalised tables) accessed through the SQLAlchemy ORM** and an HTML/CSS/vanilla JavaScript frontend. Forest-green, ivory and copper interface. No React, Node.js or database server required.

## Start here
1. **SETUP_HINGLISH.md** — installation, OpenRouter/Gemini credentials, manual fields and troubleshooting.
2. **PROJECT_EXPLAINED.md** — every technology/module, database flow, scoring and viva notes.
3. **TESTING.md** — what was tested, and what still requires your real API account.

## Features
- Real registration/login/logout; salted password hashes and expiring cookie sessions.
- Normalised relational schema: users, auth_sessions, resumes, interviews, questions, answers, evaluations, evaluation_criteria, interview_reports — with foreign keys, unique constraints, CHECK constraints and `ON DELETE CASCADE`.
- Everything lives in one local file, `intervue.sqlite3`; `schema.sql` (real `CREATE TABLE` statements) and `docs/ER-DIAGRAM.svg` are generated from the ORM models.
- Authenticated PDF upload and text extraction; editable resume text and explicit provider consent.
- AI-generated, resume-informed questions for three roles, three difficulties, HR/Technical/Mixed interviews.
- Five-question interviews with server-side answer ordering, resumable saved sessions and private history.
- Per-answer AI feedback, strengths, improvement suggestions and example approaches.
- Four-criterion scoring: backend-computed answer, category and overall scores.
- Persistent reports, dashboard averages/best scores, text export and browser print/PDF.
- Interview deletion and account/data deletion.
- OpenRouter or Gemini adapters selected using `.env`. Optional `OPENROUTER_FALLBACK_MODELS` lets OpenRouter try backup models only when the main one errors; the report stores the model that actually answered.

There are **no fixed demo scores and no silent template fallback** in this version. A configured model is required to start an interview or generate feedback. Registration, PDF extraction and existing saved history do not require AI access.

## Quick start (Windows Command Prompt)
```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
copy .env.example .env
```
Edit `.env` (AI provider key + model only — the database needs no setup), then:
```bat
python check_setup.py --live
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
The 9 tables are created automatically inside `intervue.sqlite3` on first start.
Open http://localhost:8000 ; interactive API docs at http://localhost:8000/docs.

Alternatively use `SETUP_WINDOWS.bat`, fill `.env`, then `START_WINDOWS.bat`. Use Python 3.11+ recommended (tested in Python 3.13 on Linux; Windows commands supplied).

## Upgrade from the synopsis prototype
Extract this as a **new folder**. Do not only replace frontend files: the backend, the AI layer and the database schema all changed (JSON columns became 9 relational tables). Create a new account. Old `prototype.sqlite3` records are not imported; keep the previous project as a backup.

## Scope and boundaries
This is a complete implementation of the agreed **local text-based student project**, not a production-hardened public service. It does not include email verification, password recovery, OCR, voice/video interviews or deployment. See the security/limitations section in PROJECT_EXPLAINED.md before considering public access.

The application does not retain uploaded PDF files. It **does** store the extracted resume text (so a saved interview can be reopened), plus account name/email, password hashes, session-token hashes, generated questions, submitted answers, rubric scores and AI reports. Third-party AI providers process the reviewed resume text and Q&A; their retention policies apply. The local `intervue.sqlite3` file is not encrypted: protect your laptop, the file and your backups, and never commit it.

## Test
```bat
python -m pytest -q
```
Tests use isolated temporary storage and simulated AI responses, not real provider credits.

## Official provider references
- OpenRouter REST quickstart: https://openrouter.ai/docs/quickstart
- OpenRouter model catalogue: https://openrouter.ai/models
- Gemini generateContent documentation: https://ai.google.dev/gemini-api/docs/generate-content/get-started
- Google AI Studio API keys: https://aistudio.google.com/apikey

Model IDs, availability, pricing and quotas can change. Use a model available in your account and verify it using the included connection checker.
