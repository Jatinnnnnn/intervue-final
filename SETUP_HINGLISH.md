# Bhai, project yahan se run karna

## 1. Is version mein kya badla?
Ab login real hai. Har account ki history alag hai. Questions aur feedback actual configured AI provider se aayenge. Score fake/static nahi hai: AI ki rubric ratings par backend calculation hoti hai.

**Tere bina jo cheez main fill nahi kar sakta: teri API key aur tere account mein available model ka exact ID.** Dono `.env` mein locally dalne hain, chat mein nahi.

**Database:** SQLite hi hai (koi server/installation nahi), par ab **9 proper tables** hain — `users`, `auth_sessions`, `resumes`, `interviews`, `questions`, `answers`, `evaluations`, `evaluation_criteria`, `interview_reports` — SQLAlchemy ORM se bane hue, foreign keys + constraints + cascade ke saath. Sab kuch ek file `intervue.sqlite3` mein save hota hai.

## 2. Purane project ko replace kaise karna?
- Purana server terminal mein `Ctrl + C` se band kar.
- Naya ZIP **alag folder** mein extract kar: `intervue-complete`.
- Sirf frontend replace mat karna; backend bhi naya hai.
- Purana folder backup ke liye rehne de.
- Purana shared demo database import nahi hoga. Naye app mein account create karna hai.

## 3. Sabse aasaan Windows setup
1. Python 3.11 ya newer install kar; **Add Python to PATH** tick kar.
2. Extracted `intervue-complete` folder mein `SETUP_WINDOWS.bat` run kar.
3. Ye `.venv`, packages aur `.env` (agar missing ho) bana dega. Internet chahiye.
4. `.env` ko VS Code mein open kar aur **AI provider key/model** fill kar. Database ke liye kuch nahi karna — `intervue.sqlite3` file khud ban jati hai.
5. Check kar: `python check_setup.py --live`.
6. `START_WINDOWS.bat` run kar.
7. Browser: **http://localhost:8000**.

Bat file security warning aaye to pehle text editor mein file inspect kar sakta hai; isme Python setup aur local server start commands hi hain. Managed college laptop mein installation permission ki zaroorat ho sakti hai.

## 4. VS Code se manually run karna
VS Code → File → Open Folder → `intervue-complete`.
Terminal → New Terminal → **Command Prompt** profile select kar.

```bat
python --version
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
copy .env.example .env
```

**Copy command sirf pehli baar chala:** agar `.env` pehle se filled hai to overwrite mat kar.

Phir `.env` edit kar. File ka naam **exactly `.env`** hona chahiye, `.env.txt` nahi. Windows Explorer mein file extensions visible kar lena.

### Option A — OpenRouter
1. https://openrouter.ai par apna account open kar.
2. Account ke API Keys section se key create kar: https://openrouter.ai/settings/keys.
3. https://openrouter.ai/models par suitable text/chat model choose kar.
4. Model ka **exact API ID/slug** copy kar, sirf human-readable display name nahi.
5. Pricing/credit/quota check kar. Free-labelled models bhi availability/rate limits se affected ho sakte hain.
6. `.env` mein:

```dotenv
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=PASTE_YOUR_REAL_OPENROUTER_KEY_HERE
OPENROUTER_MODEL=PASTE_EXACT_MODEL_ID_HERE
GEMINI_API_KEY=
GEMINI_MODEL=
```

Above values placeholders hain, valid credentials nahi. Unhe replace karna zaroori hai. Text/chat model choose kar jo structured JSON reliably return kar sake aur resume plus five answers ka context handle kare. Is app mein `max_tokens` 6500 output limit request hoti hai; provider/model ko support karna hoga.

### Option B — Gemini
1. https://aistudio.google.com/apikey open kar.
2. Apne Google account/project ki API key create/copy kar.
3. Account mein available text-generation model ka exact ID le, jo **generateContent + JSON output** support karta ho.
4. `.env` mein:

```dotenv
AI_PROVIDER=gemini
GEMINI_API_KEY=PASTE_YOUR_REAL_GEMINI_KEY_HERE
GEMINI_MODEL=PASTE_AVAILABLE_GEMINI_MODEL_ID_HERE
OPENROUTER_API_KEY=
OPENROUTER_MODEL=
```

`GEMINI_MODEL` mein preferably `models/` prefix ke bina ID likh. Account restrictions, region, quota aur billing provider dashboard se check kar.

**Gemini = demo ka backup plan (alag free quota).** OpenRouter ke 50/day khatam ho jayein to 5 minute mein switch:
1. https://aistudio.google.com/apikey → key banao (Google account, card nahi lagta).
2. `.env`: `AI_PROVIDER=gemini`, `GEMINI_API_KEY=...`, `GEMINI_MODEL=gemini-3.5-flash-lite` (ya `gemini-3.1-flash-lite`).
3. `python list_models.py` chala ke confirm karo ki wo ID teri key par available hai; nahi to list se koi **flash-lite** model lo.
4. Server restart.

Reported free limits (Oct 2026, Google officially publish nahi karta — AI Studio ke rate-limit page par apna project dekh): Flash-Lite models ~15 req/min aur ~500 req/day; plain Flash models sirf ~20 req/day. Isliye **flash-lite** lo. 1 interview = 2 requests.

**Dono providers ki key dalna compulsory nahi. Sirf selected provider ke 3 fields sufficient hain.** Provider change karne ke liye `AI_PROVIDER` badal aur corresponding key/model fill kar. App provider (OpenRouter ↔ Gemini) automatically switch nahi karta. OpenRouter ke andar optional backup models rakh sakta hai (neeche dekh).

### Free model recommendation (OpenRouter)
Verified working on **25 Oct 2026** (JSON mode supported, endpoint healthy):

```dotenv
OPENROUTER_MODEL=google/gemma-4-31b-it:free
OPENROUTER_FALLBACK_MODELS=google/gemma-4-26b-a4b-it:free,nvidia/nemotron-3-super-120b-a12b:free
```

- `OPENROUTER_FALLBACK_MODELS` optional hai (comma separated). Main model fail ho (hata diya / rate-limit / down) **tabhi** OpenRouter agla model try karta hai. Report mein wahi model save hota hai jo actually chala.
- Backup list mein sirf `:free` IDs rakh — paid backup chala to paisa lagega.
- **Purana `deepseek/deepseek-v4-flash-0731:free` OpenRouter se hat chuka hai** (Oct 2026). Use mat likh, 404 aayega.

Saare `:free` models ek hi account limit share karte hain: **20 requests/minute, 50 requests/day** (10+ credits kabhi bhi kharidne par 1000/day). Ek interview = 2 requests. Daily counter UTC midnight (5:30 AM IST) reset hota hai. `python check_setup.py` remaining quota dikhata hai.

### Model ID nahi mil raha?
Key aur `AI_PROVIDER` fill karke terminal mein:
```bat
python list_models.py
```
List se suitable text model ka ID `.env` mein paste kar. Model list mein hona access ya free usage ki guarantee nahi hai. Pricing/account permissions separately check kar.

### Actual connection check
```bat
python check_setup.py
```
Ye sirf configuration presence check hai, API call nahi.

```bat
python check_setup.py --live
```
Ye **ek chhoti real AI request** karega; provider quota/cost apply ho sakte hain. Key screen par print nahi hoti. Success ke baad bhi full interview test karna zaroori hai: tiny response success se long JSON output ki quality guarantee nahi hoti.

### Server start
```bat
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open: **http://localhost:8000**.
API docs: **http://localhost:8000/docs**.

Code edit karte waqt optional `--reload` add kar sakta hai. `.env` change ke baad reliably apply karne ke liye server `Ctrl+C` se stop karke dobara start kar. Agar system environment variables same name se already set hain, woh `.env` se priority lenge; conflicting values remove/update kar.

## 5. Manual fill checklist — exactly kya bharna hai?
| Kahan | Kya fill karna | Required? |
|---|---|---|
| `.env` | `AI_PROVIDER=openrouter` ya `gemini` | Yes, AI ke liye |
| `.env` | Selected provider ki API key | Yes, AI ke liye |
| `.env` | Selected provider ka exact model ID | Yes, AI ke liye |
| Register screen | Name, email, unique password | Yes, account ke liye |
| Interview setup | Resume PDF ya editable text/sample | Yes |
| Interview setup | Role, difficulty, HR/Technical/Mixed | Yes |
| Interview setup | Third-party processing consent checkbox | Yes |
| Interview screen | Apne 5 answers | Yes |
| `SYNOPSIS.md` | Student, roll no., guide, college, team details | College submission ke liye |

**Ye manually banane ki zaroorat nahi:** database file, tables, user IDs, interview IDs, password hashes, session tokens, scoring calculations, ER diagram (`docs/ER-DIAGRAM.svg`) aur `schema.sql` — tables app start hone par khud ban jate hain, aur diagram/SQL file `python make_er_diagram.py` / `python make_schema_sql.py` se generate hote hain.

## 6. Optional `.env` fields — abhi mat badalna
| Field | Default | Purpose |
|---|---|---|
| `DATABASE_PATH` | `intervue.sqlite3` | Database file ka naam/path (project folder ke andar) |
| `SESSION_HOURS` | `24` | Login validity; supported clamp 1–168 hours |
| `COOKIE_SECURE` | `false` | Local HTTP ke liye; HTTPS deployment mein true chahiye |
| `COOKIE_SAMESITE` | `strict` | `strict`/`lax` normal use; `none` sirf HTTPS iframe embedding ke liye |
| `AI_TIMEOUT_SECONDS` | `90` | Per AI call timeout; maximum 180 |
| `ALLOWED_ORIGINS` | Empty | Same-origin browser requests only; wildcard nahi |
| `OPENROUTER_FALLBACK_MODELS` | Empty | Optional comma-separated backup model IDs; main model fail hone par hi try hote hain (sirf `:free` rakh) |

Is project mein JWT nahi hai; **JWT_SECRET ya SECRET_KEY fill karne ki need nahi**. Opaque random session tokens use hue hain, unke hashes database mein save hote hain.

## 7. First full interview test
1. Create account. Email syntax validate hota hai, email OTP/verification nahi aata.
2. Dashboard → Interview studio.
3. `sample-resume.pdf` upload kar ya sample-resume button use kar.
4. Extracted text check/edit kar. Contact details hata de agar share nahi karna.
5. Role + difficulty + interview type choose kar.
6. AI provider consent tick kar → Generate interview.
7. Five questions ke answers submit kar. Last answer ke baad AI report generate hogi.
8. Report mein actual answer-specific feedback, rubric aur calculated score dekh.
9. Reports se reopen kar. Dashboard average/personal-best updated honge.
10. Logout aur login karke persistence check kar.
11. Doosre account se verify kar ki pehle account ki history visible nahi hai.

## 8. API cost aur privacy
- Normally successful session = **1 question-generation request + 1 batch evaluation request**.
- Invalid JSON/schema par ek correction retry ho sakta hai, isliye additional cost lag sakti hai. User retries bhi count hongi.
- Existing saved report reopen karne par new AI request nahi hoti.
- AI ki key backend mein hi hai; browser frontend ko key nahi bheji jaati.
- Resume text questions ke liye provider ko jaata hai. Evaluation mein questions + answers jaate hain.
- OpenRouter use karne par selected underlying model provider bhi data process kar sakta hai.
- PDF **file** save nahi hoti, par uska extracted text `resumes` table mein save hota hai (isi liye purana interview dobara khol kar resume dekh sakta hai). Upload se pehle phone number/address/photo jaisi cheezein hata de. Generated questions mein resume-related content ho sakta hai.
- Account deletion local app records hataati hai; external provider ki retention policies alag hain.
- API key ko GitHub, screenshots ya chat mein share mat kar. `.env` ignored hai; `.env.example` safe placeholders ke saath share ho sakta hai.

## 9. Common errors
| Error | Kya karna hai |
|---|---|
| Python not recognized | Python install/PATH fix; VS Code restart |
| No module named uvicorn | Correct venv activate kar, requirements install kar |
| Could not import app.main | Terminal ka folder wahi ho jahan `app` aur `requirements.txt` hain |
| Address already in use | Purana server stop kar; ya `--port 8002`, browser bhi 8002 |
| AI setup incomplete | `.env` filename aur selected key/model fields check; server restart |
| Provider rejected access | Key expired/invalid ya model permission missing |
| Requires credits/billing | Provider account ka billing/credit check |
| OpenRouter free-model limit reached (… of 50 requests left) | OpenRouter ka apna free cap: **20/min, 50/day** (sab `:free` models mila ke, poore account par). `python check_setup.py` → "Free-model requests today: X used / 50". Reset 5:30 AM IST. Options: wait · OpenRouter par $10 credits (→ 1000/day) · `AI_PROVIDER=gemini` (alag free quota, neeche dekh) |
| The model's provider is rate limiting right now | Google/Nvidia ka upstream throttle — 1 min wait karke retry, ya `OPENROUTER_FALLBACK_MODELS` set kar (dusre provider ka model, e.g. `xingchen-agi/xing4.0-29b-a4b:free`) |
| Model "..." was not found at the provider / AI request failed (HTTP 404) | Model ID OpenRouter se hat gaya hai. `python list_models.py` chala, listed `:free` ID `.env` mein daal, server restart. Example: `google/gemma-4-31b-it:free` |
| AI request failed (HTTP 400) ... Provider said: ... | Provider ka asli message screen par aata hai; usually model JSON mode support nahi karta ya `max_tokens` limit se bada hai — dusra text model choose kar |
| Output did not match format | More capable text model choose kar, retry; no fake report save hoti |
| Provider timeout | Internet/model check; saved answers safe hain, report retry kar |
| Not enough readable text | Scanned PDF ki jagah Word/Docs se exported text-based PDF use kar |
| Login lost between tabs/URLs | `localhost` aur `127.0.0.1` mix mat kar; cookie origin alag hota hai |
| DATABASE PROBLEM / database file corrupt | Server band kar, `intervue.sqlite3` ka backup le, file delete kar — app start hote hi 9 tables dobara ban jayenge |
| Forgot password | Password recovery not implemented; disposable account use kar ya local data reset (destructive) |

### Complete local reset — sirf jab data delete karna ho
Server stop kar. `intervue.sqlite3` (aur agar present hon to `intervue.sqlite3-wal` / `intervue.sqlite3-shm`) ko backup lekar delete kar. Restart par khaali database aur 9 tables dobara ban jayenge.

**Sab users aur interviews delete ho jayenge.** Normal deletion ke liye UI use karna better hai.

### Tables ko aankhon se dekhna (demo/screenshot ke liye) — optional
**DB Browser for SQLite** free tool hai: https://sqlitebrowser.org → "Open Database" → `intervue.sqlite3` → *Database Structure* tab mein 9 tables dikhengi (columns, types, foreign keys), *Browse Data* tab mein actual rows. Iske liye project mein kuch install karne ki zaroorat nahi; same schema `schema.sql` file mein text form mein bhi hai.

### Agli baar
Sirf `START_WINDOWS.bat` run kar. Venv/dependencies dobara install karne ki zaroorat nahi jab tak environment delete nahi hota.

### macOS/Linux
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env (AI provider key + model)
python check_setup.py --live
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
