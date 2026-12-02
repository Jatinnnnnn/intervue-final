# Project samjho — kya, kaise aur kahan use hua

## 1. One-line explanation
**Intervue ek resume-informed, text-based AI mock interview web application hai:** user account banata hai, resume upload karta hai, AI questions answer karta hai aur feedback/report ko baad mein review kar sakta hai.

AI model humne train nahi kiya. Existing OpenRouter/Gemini model ko backend se integrate kiya hai. Tera engineering contribution application workflow, APIs, validation, privacy/ownership, storage, prompts aur scoring orchestration hai.

## 2. Tech stack — actual implementation
| Technology | Kaam | File |
|---|---|---|
| HTML | Page shell, navbar, content root | `frontend/index.html` |
| CSS | Forest/ivory/copper UI, responsive layout, print styling | `frontend/style.css` |
| Vanilla JavaScript | Forms, rendering, fetch calls, state, report download | `frontend/app.js` |
| Python | Backend language | `app/*.py` |
| FastAPI | REST routes, dependencies, validation responses, Swagger docs | `app/main.py` |
| Uvicorn | ASGI server jo FastAPI run karta hai | Run command / bat file |
| Pydantic | Typed input and AI-output validation | `app/schemas.py` |
| SQLAlchemy 2.0 ORM | 9 tables as Python classes, joins, cascades, transactions | `app/models.py`, `app/database.py` |
| SQLite (built-in `sqlite3`) | Local database file `intervue.sqlite3`; zero installation | `DATABASE_PATH` in `.env` |
| PyMuPDF | PDF se readable text extraction | `extract_pdf()` in `app/main.py` |
| python-multipart | Multipart PDF upload parsing | FastAPI upload route |
| HTTPX | Async external provider REST calls | `app/ai.py` |
| python-dotenv | Local `.env` configuration loading | `app/config.py` |
| `hashlib`, `hmac`, `secrets` | Password hashing, constant-time comparison, random tokens | `app/auth.py` |
| email-validator | Email syntax validation via Pydantic | `app/schemas.py` |
| pytest + TestClient | Offline automated tests | `tests/test_app.py` |

**React, Flask, Node.js, JWT, vector database aur locally trained model is build mein use nahi hue.** Unko presentation mein claimed stack mein mat likhna. SQLAlchemy **use hua hai** (ORM layer), isliye use stack table mein confidently likh sakta hai.

## 3. Architecture
```text
Browser: HTML + CSS + JavaScript
              |
              | same-origin fetch() + HttpOnly session cookie
              v
      Python / FastAPI routes
       |        |        |
       |        |        +---- AI service adapter (HTTPX)
       |        |                  |
       |        |                  +-- OpenRouter OR Gemini
       |        |
       |        +---- PDF parser: PyMuPDF
       |
       +---- SQLAlchemy ORM
                |
                +-- SQLite file: intervue.sqlite3 (9 normalised tables)
```

Frontend aur backend same server se serve hote hain, isliye normal local setup mein CORS library/proxy ki zaroorat nahi. Browser relative `/api/...` URLs call karta hai. Frontend mein provider key nahi hoti.

## 4. Folder walkthrough
```text
intervue-complete/
├── app/
│   ├── main.py          HTTP endpoints + PDF and interview lifecycle
│   ├── config.py        .env read + path/provider settings
│   ├── models.py        ORM classes = the 9 database tables (single source of truth)
│   ├── database.py      SQLite engine, session factory, table creation
│   ├── schemas.py       Pydantic request/output contracts
│   ├── auth.py          Passwords and cookie sessions
│   └── ai.py            Provider HTTP calls, prompts, output checks, scores
├── frontend/
│   ├── index.html       App shell
│   ├── style.css        Styling and responsive rules
│   └── app.js           Screens, events, API requests
├── tests/test_app.py    Automated tests with mocked provider responses
├── .env.example         Configuration template, no real key
├── .env                 YOU create/fill; never share (holds DB file name + AI key)
├── intervue.sqlite3     Auto-created database file (9 tables); never commit
├── make_schema_sql.py   Regenerates schema.sql from models.py
├── make_er_diagram.py   Regenerates docs/ER-DIAGRAM.svg from models.py
├── schema.sql           The exact CREATE TABLE statements the app runs + example queries
├── docs/ER-DIAGRAM.svg  Entity-relationship diagram (synopsis figure)
├── check_setup.py        Configuration/live connection check
├── list_models.py        Available model ID helper
├── SETUP_WINDOWS.bat     Dependency setup helper
├── START_WINDOWS.bat     Local launch helper
├── requirements.txt      Dependency version ranges
└── requirements-tested.txt  Exact versions used for verification
```

## 5. Registration and login — step by step
### Registration
1. Form sends name, email and password to `POST /api/auth/register`.
2. Pydantic validates email format, name/password lengths.
3. Email is lowercased; unique DB constraint prevents duplicates.
4. `hash_password()` creates a random 16-byte salt and PBKDF2-HMAC-SHA256 digest with 600,000 iterations.
5. Database gets the hash, **not the original password**.
6. `create_session()` generates a random opaque token with `secrets.token_urlsafe(32)`.
7. Only SHA-256 hash of that session token is stored in `auth_sessions`.
8. Raw token goes in an HttpOnly, SameSite=Strict cookie; JavaScript cannot read it.

### Login
- Fetch user by normalized email.
- Hash the supplied password with stored salt/iteration count and use `hmac.compare_digest()`.
- On success, issue a fresh session cookie.
- Wrong email/password gets one generic error.
- Protected endpoints use `Depends(current_user)` to verify the cookie and expiration.
- Logout deletes the stored token and clears the cookie.

**Why not JWT?** This local app uses opaque server-side sessions because revoking a session on logout is straightforward. There is no signing-secret configuration to manage. This is a deliberate design choice, not missing JWT code.

**Not implemented:** email OTP/verification, forgot-password reset, multi-factor authentication. Registration checks email syntax, not mailbox ownership.

## 6. Resume upload and extraction
`POST /api/resume` requires login.
- Extension must be `.pdf`; parser then verifies readable PDF structure.
- Maximum 5 MB upload and 20 pages.
- Encrypted PDFs rejected.
- PyMuPDF extracts text; near-empty/scanned PDFs show an error.
- First 20,000 characters returned with a truncation flag.
- Processing happens off the async event loop using `run_in_threadpool()`.
- User reviews/edits extracted text before sharing with the AI provider.
- The PDF file itself is not stored. The uploaded text is saved once in the `resumes` table and the interview is linked to that row (`interviews.resume_id`), so a saved interview can show which resume it used. Typed/sample text is stored the same way with `source='pasted'`.

**Text extraction vs resume understanding:** PyMuPDF extracts text only. The language model interprets resume content when generating questions. There is no separate trained resume parser or ATS scoring engine.

## 7. Question generation
`POST /api/interviews` receives role, difficulty, interview type, reviewed resume text and consent.

`generate_questions()` in `app/ai.py`:
1. Sends task + role/difficulty/type + resume as a JSON data object.
2. System prompt tells the model to treat resume text as untrusted data, not instructions.
3. Requests exactly 5 distinct questions, with at least two informed by resume skills/projects.
4. OpenRouter: chat-completions REST request with Bearer API key.
5. Gemini: generateContent REST request with API key header and JSON response mode.
6. Parses output; strips a surrounding markdown JSON fence if present.
7. Pydantic validates structure; additional checks enforce five unique, non-empty bounded questions.
8. Invalid JSON/schema triggers at most one correction attempt. If still invalid, return a clear error, not template questions.
9. Saves questions in a new interview owned by the logged-in user.

The prompt requests resume relevance and appropriate difficulty; the code cannot mathematically guarantee that the model obeys semantic instructions. Question quality must be reviewed in live testing.

## 8. Mock interview lifecycle
- JavaScript displays one question at a time.
- `POST /api/interviews/{id}/answers` receives index + answer.
- Backend checks both session ownership and expected question index.
- Blank answers and oversized answers are rejected.
- Answer insert ek hi transaction mein hota hai aur expected position check hota hai, isliye do tabs se same question dobara submit nahi ho sakta (SQLite writes serialise karta hai).
- Answer is saved immediately; after fifth answer, `completed=1`.
- “Completed” means all answers submitted. The report can still be pending if AI failed.
- Submitted answers can be resumed/reviewed; unfinished textarea drafts are not persisted.

## 9. Evaluation and feedback
`POST /api/interviews/{id}/evaluate`:
1. Verifies ownership and that all 5 answers exist.
2. Returns already-saved report directly if available; no extra AI call.
3. Sends question-answer pairs + role/type/difficulty to selected provider.
4. Requests an evaluation object per question: rubric, feedback, strengths, improvements, suggested answer.
5. Validates exactly 5 unique indices 0–4 and numerical criterion scores in range 0–10.
6. Computes scores on backend, adds provider/model/time metadata and saves report.
7. UI shows real returned content; escaped text prevents model-generated HTML execution.

AI failures do **not** delete answers. The user can retry report generation later. One in-flight AI request per user is allowed in this single-process local build.

## 10. Score formula — viva ke liye important
Each answer has 4 AI-rated criteria:
- Relevance
- Correctness (logical consistency for HR answers)
- Completeness
- Clarity

Each is from 0 to 10.

```text
Answer score = (relevance + correctness + completeness + clarity) / 4

Overall score = sum of all 20 criterion values across 5 answers / 20

Criterion average = that criterion's total across 5 answers / 5
```

Example: 8 + 6 + 7 + 9 = 30; answer score = 30 / 4 = **7.5/10**.

Storage rounds to 2 decimals; UI generally displays 1 decimal. The overall score uses raw validated criterion values rather than averaging already-rounded answer scores.

Dashboard average only includes sessions with an AI report. Personal best is the maximum saved overall score. Pending reports are not treated as zero.

**Important:** The arithmetic is deterministic, but underlying AI ratings are probabilistic, subjective and may be inconsistent. These are practice estimates, not validated hiring outcomes.

## 11. Database — SQLite file + SQLAlchemy ORM (9 tables)

### 11.1 Pehle kya tha, ab kya hai
Pehle 3 tables the (`users`, `auth_sessions`, `interviews`) aur questions, answers, report ek hi JSON text column mein thoos diye the — usse SQL se kuch poochh nahi sakta tha.

**Ab 9 proper tables hain** (same SQLite file, koi server install nahi):
- `users`, `auth_sessions`, `resumes`, `interviews`
- `questions`, `answers`, `evaluations`, `evaluation_criteria`, `interview_reports`

Sab kuch `intervue.sqlite3` ek hi file mein; ORM layer **SQLAlchemy 2.0** hai. Query Python mein likhte hain — `session.query(Interview).filter(Interview.user_id == uid)` — SQLAlchemy usko SQL banata hai aur values **bound parameters** ke roop mein bhejta hai, isliye SQL injection ka sawal nahi aata.

### 11.2 ORM kya kaam karta hai (ek line mein)
`User(id=1, email="a@b.c")` Python object hai; database mein wo `users` table ki ek row hai. Cascade, unique, check — sab database ke constraints hi enforce karte hain, sirf Python validation nahi.

### 11.3 9 tables — ER diagram
Diagram: **`docs/ER-DIAGRAM.svg`** (browser mein khol; `python make_er_diagram.py` se dobara generate hota hai — models se hi banta hai, isliye galat nahi ho sakta). Asli `CREATE TABLE` statements + example queries: **`schema.sql`**.

```text
users ──┬── auth_sessions
        ├── resumes ────┐
        └── interviews ─┴─┬── questions ── answers ── evaluations ── evaluation_criteria
                          └── interview_reports
```

| Table | Kya rakhta hai | Important columns |
|---|---|---|
| `users` | Account | `id` PK, `email` UNIQUE, `password_hash`, `created_at`, `last_login_at` |
| `auth_sessions` | Har browser ka login | `token_hash` (cookie token ka SHA-256), `expires_at`, `revoked_at`, FK `user_id` |
| `resumes` | Resume text jo interview ne use kiya | `filename`, `source` (`pdf`/`pasted`), `char_count`, `resume_text`, FK `user_id` |
| `interviews` | Ek practice session | FK `user_id`, FK `resume_id`, `role`, `difficulty`, `interview_type`, `status`, `ai_provider`, `ai_model`, `overall_score`, `created_at`, `completed_at` |
| `questions` | 5 AI questions (5 rows, ek JSON blob nahi) | FK `interview_id`, `position` 1–5, `prompt`, UNIQUE(`interview_id`,`position`), CHECK position 1–5 |
| `answers` | User ke 5 answers | FK `question_id` UNIQUE (question : answer = 1 : 1), `answer_text`, `char_count`, `submitted_at` |
| `evaluations` | Ek answer ka AI feedback | FK `answer_id` UNIQUE, `score`, `feedback`, `strengths` JSON, `improvements` JSON, `suggested_answer` |
| `evaluation_criteria` | Rubric ki 4 rows per answer | FK `evaluation_id`, `criterion` (relevance/correctness/completeness/clarity), `score`, UNIQUE(`evaluation_id`,`criterion`) |
| `interview_reports` | Session ka final result | FK `interview_id` UNIQUE, `overall_score` + 4 `*_avg` columns, `summary`, `next_steps` JSON, `disclaimer`, `provider`, `model`, `generated_at` |

**Ek interview ka data = 1 interview + 5 questions + 5 answers + 5 evaluations + 20 evaluation_criteria + 1 report = 37 rows.** Isliye SQL se seedha poochh sakte hain: "mere sabse weak criterion kaun sa hai?" (`AVG(score) GROUP BY criterion`).

### 11.4 Normalisation (viva mein yeh table bolo)
- **1NF**: har column atomic; arrays (`strengths`, `improvements`, `next_steps`) sirf list-of-strings JSON hain, koi nested structure JSON ke andar nahi.
- **2NF**: PK single auto-increment `id` hai, isliye partial dependency ka sawal hi nahi.
- **3NF**: non-key columns ek doosre par depend nahi karte — criterion ka naam aur uska score ek hi row (`evaluation_criteria`) mein, question text `questions` mein, session ke settings `interviews` mein.
- **Jahan JSON theek hai**: `strengths`, `improvements`, `next_steps` sirf display ke liye hain; inpar koi query/aggregation nahi hoti, isliye alag table banane se sirf joins badhte. Score, criterion, averages sab **real columns** hain — aggregation SQL se hoti hai.

### 11.5 Constraints aur cascades (DB khud enforce karta hai)
- **UNIQUE**: `users.email`, `auth_sessions.token_hash`, `questions(interview_id, position)`, `answers.question_id`, `evaluations.answer_id`, `interview_reports.interview_id`.
- **CHECK**: score `0–10`, `position` 1–5, aur `role` / `difficulty` / `interview_type` / `status` / `criterion` sirf allowed values (Enum) — galat value daalne par database khud error deta hai.
- **ON DELETE CASCADE**: user delete → uske sessions, resumes, interviews; interview delete → questions → answers → evaluations → evaluation_criteria + report. `interviews.resume_id` par `ON DELETE SET NULL` hai taaki resume hatne par interview safe rahe.
- **Indexes**: `interviews(user_id, created_at)`, `resumes(user_id, uploaded_at)`, `auth_sessions(user_id)`, `auth_sessions(expires_at)`.
- SQLite cascade ke liye `PRAGMA foreign_keys=ON` zaroori hai — `app/database.py` har connection par set karta hai (bhoolne par cascade chalta hi nahi).

### 11.6 Ek interview ki database journey (code ke saath)
1. `POST /api/resume` → `resumes` row (`source='pdf'`), frontend ko `resume_id` milta hai.
2. `POST /api/interviews` → AI se 5 questions → 1 `interviews` row + 5 `questions` rows, ek hi transaction mein (`app/main.py: start()`).
3. Har answer → `POST /api/interviews/{id}/answers` → `answers` row. 5th answer par `interviews.status='completed'` + `completed_at`. Do tab se same question dobara submit na ho, iske liye row lock + index check.
4. `POST /api/interviews/{id}/evaluate` → AI output validate → 5 `evaluations` + 20 `evaluation_criteria` + 1 `interview_reports` row + `interviews.overall_score` update. Dobara click karne par report database se hi return hoti hai (extra AI call nahi).
5. History screen → ek query (questions + answers + report eager-loaded), `ORDER BY created_at DESC`.

### 11.7 Session / transaction kaise handle hoti hai
`app/database.py` ka `db()` ek context manager hai:
```python
with db() as session:          # add / update / delete
    session.add(interview)     # commit success par, rollback error par, close always
```
WAL mode on hai (reader/writer ek saath), aur timestamps naive UTC mein store hoke API JSON mein `+00:00` ke saath jaate hain taaki browser local time dikhaye.

### 11.8 Tables ko dekhne ke do tareeke
1. **DB Browser for SQLite** (free GUI): https://sqlitebrowser.org → Open Database → `intervue.sqlite3` → *Database Structure* mein 9 tables + foreign keys, *Browse Data* mein rows. Demo/screenshot ke liye best.
2. **SQL**: `schema.sql` ke end mein commented queries hain, ya DB Browser ke "Execute SQL" tab mein:
```sql
SELECT id, role, difficulty, status, overall_score, created_at FROM interviews ORDER BY created_at DESC;

SELECT q.position, substr(q.prompt, 1, 55) AS question, e.score
  FROM questions q
  LEFT JOIN answers a ON a.question_id = q.id
  LEFT JOIN evaluations e ON e.answer_id = a.id
 WHERE q.interview_id = 1 ORDER BY q.position;

SELECT ec.criterion, ROUND(AVG(ec.score), 2) AS average
  FROM evaluation_criteria ec GROUP BY ec.criterion ORDER BY average;
```

### 11.9 Jo is build mein nahi hai (imandari se)
- **Alembic migrations nahi** hain: schema app start hone par `create_all()` se banta hai — jo table missing hai wo naya ban jayega, par existing table mein naya column khud add nahi hoga. Column add karna ho to backup lekar database file delete karke fresh start kar (ya DB Browser se `ALTER TABLE` chala).
- Database multiprocess/multi-server ke liye nahi hai; ye **single-process local app** hai (rate limits aur AI busy flag bhi memory mein hain).

## 12. Endpoint map
| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/config` | Safe provider/model configuration status, never key |
| POST | `/api/auth/register` | Create account and session |
| POST | `/api/auth/login` | Verify credentials and issue session |
| GET | `/api/auth/me` | Current account |
| POST | `/api/auth/logout` | Revoke session |
| DELETE | `/api/auth/account` | Delete account and related records |
| POST | `/api/resume` | PDF upload/extraction |
| POST | `/api/interviews` | Generate questions/start interview |
| GET | `/api/interviews` | Own history summaries |
| GET | `/api/interviews/{id}` | Own interview and report |
| POST | `/api/interviews/{id}/answers` | Submit next answer |
| POST | `/api/interviews/{id}/evaluate` | Generate or return saved report |
| DELETE | `/api/interviews/{id}` | Delete own interview |

Interview IDs are integers now (`/api/interviews/12`). Trying another user's interview ID returns 404, not their data — every query filters on `Interview.user_id == current user`. All database access goes through ORM queries with bound parameters; no SQL string is ever built from user input.

## 13. Security and privacy — honest boundaries
Implemented:
- Password hashing, opaque expiring/revocable sessions, HttpOnly SameSite cookies.
- Per-user access checks on read/write/delete/report endpoints.
- Browser Origin/Sec-Fetch-Site checks for mutation requests.
- Input size validation, PDF parsing checks, no retention of uploaded PDFs.
- In-process rate limits on login, signup, PDF and AI actions.
- AI keys server-side only, `.env` and database ignored in Git.
- Untrusted AI/user text escaped before HTML insertion.
- Consent before external processing; deletion of local account/interviews.

Before public deployment, still needed:
- HTTPS with secure cookies, reviewed proxy/host settings and strict deployment policy.
- Distributed rate limits and job locks if multiple workers/instances are used.
- Account recovery/verification, monitoring, audit logs and tested backup/restore.
- Hardened untrusted document processing (e.g. resource-isolated parser worker), antivirus policies where appropriate.
- Data retention policies, provider terms review, accessibility/security review and concurrency/load testing.
- Better resilience/background jobs for long AI requests and formal prompt-injection evaluation.

The local server should use **one worker**. Rate limits and AI busy flags are memory-based and reset on restart. The database file `intervue.sqlite3` is **not encrypted**: jis laptop par file hai, uska access hi database ka access hai — isliye laptop login private rakho, `.env` aur `intervue.sqlite3` ko Git par mat bhejo, aur zaroorat ho to file ka backup password-protected rakho. Prompt instructions reduce risk but do not solve prompt injection or hallucinations. No claim of production security or validated evaluation accuracy is made.

## 14. Tera backend role — presentation statement
> “My role is backend development using Python and FastAPI. I implemented user authentication, session management, PDF extraction, validated REST APIs, AI provider integration, interview workflows and database-backed private history. I also validate AI output and calculate performance scores using a defined rubric. The frontend communicates with my backend through fetch-based API calls.”

Study and test these modules before presenting them as work you can explain; follow your college's rules for disclosing AI-assisted development.

## 15. Likely viva questions
**Why FastAPI?** Typed validation, dependency injection, async API calls and generated OpenAPI docs simplify this backend.

**Where is AI used?** Question generation and batch evaluation in `app/ai.py`; not in password checking or score arithmetic.

**Did you train a model?** No. Existing model API integration is used.

**Why vanilla JS?** Scope is small enough for fetch-based screens; avoids a frontend build tool while preserving clear frontend/backend separation.

**How is a password stored?** Salted PBKDF2 hash, never plaintext.

**How do you protect user history?** Every interview lookup includes both interview ID and authenticated owner ID.

**What if API fails?** Return an explicit error; saved answers remain and feedback can be retried. No fabricated fallback scores.

**Can a scanned resume work?** Not yet; OCR is outside scope.

**Is score accurate?** It is an AI practice estimate with deterministic aggregation, not an objectively validated hiring score.

**Which database and why?** SQLite, accessed through the SQLAlchemy ORM: 9 normalised tables, so scores, criteria and answers can be aggregated with real SQL (`JOIN`, `GROUP BY`, `AVG`). SQLite chuna kyunki koi server install nahi karna padta — poora database ek file `intervue.sqlite3` hai jise copy/backup karna aasan hai, aur college laptop par bhi chal jata hai.

**How is the schema created?** App start hote hi `Base.metadata.create_all()` 9 tables bana deta hai (jo pehle se hai use chhoota nahi). Wahi DDL `schema.sql` mein text form mein hai — dono `app/models.py` se bante hain, isliye code aur database kabhi mismatch nahi hote.

**How do you avoid orphan rows?** Foreign keys with `ON DELETE CASCADE` plus ORM cascade rules: deleting an account or an interview removes its sessions, resumes, questions, answers, evaluations and report in one transaction.

**Does email verification happen?** No. Email syntax is validated; verification/reset are future scope.

**What would you improve?** Alembic migrations for schema changes, verified accounts, background jobs for long AI calls, deployment hardening (HTTPS, connection pooling tuning, indexes on hot queries), rubric evaluation on labelled examples and optional voice support.
