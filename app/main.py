"""HTTP routes: authentication, PDF extraction, interviews and private reports.

Every database call goes through SQLAlchemy sessions (app/database.py) and the
normalised ORM models (app/models.py). No raw SQL strings are built by hand.
"""
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from urllib.parse import urlsplit

import pymupdf
from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from . import ai
from .auth import (DUMMY_HASH, clear_session, create_session, current_user,
                   hash_password, verify_password)
from .config import ALLOWED_ORIGINS, ROOT, configuration_status
from .database import db, init_db
from .models import (CRITERIA, Answer, Evaluation, EvaluationCriterion, Interview,
                     InterviewReport, Question, Resume, User, utcnow)
from .schemas import Answer as AnswerIn
from .schemas import Login, Register, Setup


@asynccontextmanager
async def lifespan(app):
    try:
        init_db()
    except OperationalError as exc:
        print('\n=== DATABASE CONNECTION FAILED ===')
        print(exc)
        print('The database is the local SQLite file from DATABASE_PATH in .env.')
        print('If the file is corrupted, stop the server, back it up, delete it and')
        print('start again: the 9 tables are recreated automatically.\n')
        raise
    yield


app = FastAPI(title='Intervue API', version='2.0.0', lifespan=lifespan)
rate_buckets = defaultdict(deque)
busy_users = set()  # single-process guard: one AI request per user at a time


def now_iso(value):
    """Naive UTC from the database -> ISO string with offset, so browsers convert it."""
    return value.replace(tzinfo=timezone.utc).isoformat()


def limit(key, maximum, seconds=60):
    moment = time.monotonic()
    if len(rate_buckets) > 10000:
        for k in list(rate_buckets):
            if not rate_buckets[k] or moment - rate_buckets[k][-1] > 3600:
                del rate_buckets[k]
    bucket = rate_buckets[key]
    while bucket and bucket[0] < moment - seconds:
        bucket.popleft()
    if len(bucket) >= maximum:
        raise HTTPException(429, 'Too many requests. Please wait before trying again.')
    bucket.append(moment)


@app.middleware('http')
async def browser_safety(request, call_next):
    if request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        # Browser origin must match the Host header (scheme-independent, so HTTPS proxies work) or be allow-listed.
        origin = request.headers.get('origin')
        if origin and origin != 'null':
            origin_host = urlsplit(origin).netloc.lower()
            if origin_host != request.headers.get('host', '').lower() and origin.rstrip('/') not in ALLOWED_ORIGINS:
                return JSONResponse({'detail': 'Cross-origin requests are not allowed.'}, status_code=403)
        elif origin == 'null':
            return JSONResponse({'detail': 'Requests from an opaque origin are not allowed.'}, status_code=403)
        if request.headers.get('sec-fetch-site') == 'cross-site':
            return JSONResponse({'detail': 'Cross-site requests are not allowed.'}, status_code=403)
        length = request.headers.get('content-length', '0')
        if length.isdigit() and int(length) > 6 * 1024 * 1024:
            return JSONResponse({'detail': 'Request too large. PDF limit is 5 MB.'}, status_code=413)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'same-origin'
    if request.url.path.startswith('/api/') or request.url.path == '/':
        response.headers['Cache-Control'] = 'no-store'
    return response


# --------------------------------------------------------------------------- serialisers

def criteria_dict(evaluation):
    return {name: float(next(c.score for c in evaluation.criteria if c.criterion == name))
            for name in CRITERIA}


def report_dict(interview):
    report = interview.report
    if report is None:
        return None
    evaluations = []
    for question in interview.questions:                    # already ordered by position
        answer = question.answer
        if answer is None or answer.evaluation is None:
            continue
        evaluation = answer.evaluation
        evaluations.append({'question_index': question.position - 1,
                            'score': float(evaluation.score),
                            'rubric': criteria_dict(evaluation),
                            'feedback': evaluation.feedback,
                            'strengths': list(evaluation.strengths or []),
                            'improvements': list(evaluation.improvements or []),
                            'suggested_answer': evaluation.suggested_answer})
    return {'overall_score': float(report.overall_score),
            'rubric': {'relevance': float(report.relevance_avg),
                       'correctness': float(report.correctness_avg),
                       'completeness': float(report.completeness_avg),
                       'clarity': float(report.clarity_avg)},
            'summary': report.summary,
            'next_steps': list(report.next_steps or []),
            'disclaimer': report.disclaimer,
            'provider': report.provider,
            'model': report.model,
            'generated_at': now_iso(report.generated_at),
            'evaluations': evaluations}


def interview_dict(interview):
    """Shape the frontend already expects, built from the normalised tables."""
    return {'id': interview.id,
            'created': now_iso(interview.created_at),
            'role': interview.role,
            'difficulty': interview.difficulty,
            'interview_type': interview.interview_type,
            'completed': 1 if interview.status == 'completed' else 0,
            'status': interview.status,
            'provider': interview.ai_provider,
            'model': interview.ai_model,
            'overall_score': float(interview.overall_score) if interview.overall_score is not None else None,
            'resume': ({'id': interview.resume.id, 'filename': interview.resume.filename,
                        'source': interview.resume.source} if interview.resume else None),
            'questions': [q.prompt for q in interview.questions],
            'answers': [q.answer.answer_text for q in interview.questions if q.answer],
            'report': report_dict(interview)}


def load_interview(session, sid, user_id, for_update=False):
    query = (session.query(Interview)
             .options(selectinload(Interview.questions).selectinload(Question.answer)
                      .selectinload(Answer.evaluation).selectinload(Evaluation.criteria),
                      selectinload(Interview.report), selectinload(Interview.resume))
             .filter(Interview.id == sid, Interview.user_id == user_id))
    if for_update:
        query = query.with_for_update()
    interview = query.first()
    if not interview:
        # Same answer for "does not exist" and "belongs to someone else": no data leak.
        raise HTTPException(404, 'Interview not found.')
    return interview


# --------------------------------------------------------------------------- basic routes

@app.get('/api/config')
def config():
    status = configuration_status()
    status['configured'] = bool(status['configured'])
    return status


@app.post('/api/auth/register', status_code=201)
def register(body: Register, request: Request, response: Response):
    limit(('register', request.client.host if request.client else 'local'), 5, 300)
    name = body.name.strip()
    if len(name) < 2:
        raise HTTPException(422, 'Name must contain at least two non-space characters.')
    if not body.password.strip():
        raise HTTPException(422, 'Password cannot be only spaces.')
    email = str(body.email).lower()
    user = User(name=name, email=email, password_hash=hash_password(body.password), created_at=utcnow(),
                last_login_at=utcnow())
    try:
        with db() as session:
            session.add(user)
            session.flush()
            user_id = user.id
    except IntegrityError:
        raise HTTPException(409, 'This email cannot be registered. If you already have an account, sign in.')
    create_session(user_id, response)
    return {'id': user_id, 'name': name, 'email': email}


@app.post('/api/auth/login')
def login(body: Login, request: Request, response: Response):
    email = str(body.email).lower()
    limit(('login-ip', request.client.host if request.client else 'local'), 20, 300)
    limit(('login-email', email), 10, 300)
    with db() as session:
        user = session.query(User).filter(User.email == email).first()
        valid = verify_password(body.password, user.password_hash if user else DUMMY_HASH)
        if not user or not valid:
            raise HTTPException(401, 'Incorrect email or password.')
        user.last_login_at = utcnow()
        payload = {'id': user.id, 'name': user.name, 'email': user.email}
        user_id = user.id
    clear_session(request, response)
    create_session(user_id, response)
    return payload


@app.get('/api/auth/me')
def me(user=Depends(current_user)):
    return user


@app.post('/api/auth/logout')
def logout(request: Request, response: Response):
    clear_session(request, response)
    return {'ok': True}


@app.delete('/api/auth/account')
def delete_account(request: Request, response: Response, user=Depends(current_user)):
    with db() as session:
        session.query(User).filter(User.id == user['id']).delete()
    clear_session(request, response)
    return {'deleted': True}


# --------------------------------------------------------------------------- resume ingestion

def extract_pdf(content):
    try:
        with pymupdf.open(stream=content, filetype='pdf') as document:
            if document.is_encrypted:
                raise HTTPException(400, 'Encrypted PDFs are not supported.')
            if len(document) > 20:
                raise HTTPException(400, 'Use a PDF with 20 pages or fewer.')
            text = '\n'.join(page.get_text() for page in document).strip()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, 'Cannot read this file. Upload a valid, unencrypted PDF.')
    if len(text) < 30:
        raise HTTPException(422, 'Not enough readable text. Use a text-based resume PDF; scanned PDFs require OCR, '
                                 'which is not included.')
    return text[:20000], len(text) > 20000


@app.post('/api/resume')
async def resume(file: UploadFile = File(...), user=Depends(current_user)):
    limit(('pdf', user['id']), 15)
    if not (file.filename or '').lower().endswith('.pdf'):
        raise HTTPException(400, 'Please upload a PDF file.')
    content = await file.read(5 * 1024 * 1024 + 1)
    await file.close()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, 'Maximum PDF size is 5 MB.')
    text, truncated = await run_in_threadpool(extract_pdf, content)
    with db() as session:
        record = Resume(user_id=user['id'], filename=file.filename or 'resume.pdf', source='pdf',
                        char_count=len(text), resume_text=text, uploaded_at=utcnow())
        session.add(record)
        session.flush()
        resume_id = record.id
    return {'resume_id': resume_id, 'filename': file.filename, 'text': text,
            'characters': len(text), 'truncated': truncated}


# --------------------------------------------------------------------------- interviews

@app.post('/api/interviews', status_code=201)
async def start(body: Setup, user=Depends(current_user)):
    if not body.consent:
        raise HTTPException(400, 'Consent is required before sending text to the AI provider.')
    if user['id'] in busy_users:
        raise HTTPException(409, 'An AI request is already running. Please wait.')
    limit(('ai-start', user['id']), 5, 300)

    with db() as session:
        uploaded = None
        if body.resume_id is not None:
            uploaded = (session.query(Resume)
                        .filter(Resume.id == body.resume_id, Resume.user_id == user['id']).first())
            if uploaded is None:
                raise HTTPException(404, 'That uploaded resume was not found. Upload the PDF again.')
        resume_text = uploaded.resume_text if uploaded else body.resume_text.strip()
        if len(resume_text.strip()) < 30:
            raise HTTPException(422, 'Resume text needs at least 30 non-space characters.')
        resume_id = uploaded.id if uploaded else None
        resume_filename = uploaded.filename if uploaded else 'Pasted resume text'

    busy_users.add(user['id'])
    try:
        questions = await ai.generate_questions(body.model_copy(update={'resume_text': resume_text}))
        cfg = configuration_status()
        with db() as session:
            if resume_id is None:                       # typed or sample text: keep one stored copy
                record = Resume(user_id=user['id'], filename=resume_filename, source='pasted',
                                char_count=len(resume_text), resume_text=resume_text, uploaded_at=utcnow())
                session.add(record)
                session.flush()
                resume_id = record.id
            interview = Interview(user_id=user['id'], resume_id=resume_id, role=body.role,
                                  difficulty=body.difficulty, interview_type=body.interview_type,
                                  status='in_progress', ai_provider=cfg['provider'], ai_model=ai.used_model.get() or cfg['model'],
                                  created_at=utcnow())
            session.add(interview)
            session.flush()
            for position, prompt in enumerate(questions, start=1):
                session.add(Question(interview_id=interview.id, position=position, prompt=prompt,
                                     created_at=utcnow()))
            session.flush()
            return interview_dict(load_interview(session, interview.id, user['id']))
    finally:
        busy_users.discard(user['id'])


@app.get('/api/interviews')
def history(user=Depends(current_user)):
    with db() as session:
        rows = (session.query(Interview)
                .options(selectinload(Interview.questions).selectinload(Question.answer),
                         selectinload(Interview.report))
                .filter(Interview.user_id == user['id'])
                .order_by(Interview.created_at.desc(), Interview.id.desc()).all())
        return [{'id': row.id,
                 'created': now_iso(row.created_at),
                 'role': row.role,
                 'difficulty': row.difficulty,
                 'interview_type': row.interview_type,
                 'completed': 1 if row.status == 'completed' else 0,
                 'answered_count': sum(1 for q in row.questions if q.answer is not None),
                 'score': float(row.overall_score) if row.overall_score is not None else None,
                 'has_report': row.report is not None} for row in rows]


@app.get('/api/interviews/{sid}')
def get(sid: int, user=Depends(current_user)):
    with db() as session:
        return interview_dict(load_interview(session, sid, user['id']))


@app.post('/api/interviews/{sid}/answers')
def answer(sid: int, body: AnswerIn, user=Depends(current_user)):
    text = body.answer.strip()
    if not text:
        raise HTTPException(400, 'Please enter an answer.')
    with db() as session:
        # Lock the session row so two open tabs cannot submit the same question twice.
        interview = load_interview(session, sid, user['id'], for_update=True)
        submitted = sum(1 for q in interview.questions if q.answer is not None)
        if interview.status == 'completed' or body.index != submitted:
            raise HTTPException(409, 'This question was already submitted. Reopen this session from history.')
        question = interview.questions[body.index]
        if question.answer is not None:
            raise HTTPException(409, 'This question was already submitted. Reopen this session from history.')
        session.add(Answer(question_id=question.id, answer_text=text, char_count=len(text),
                           submitted_at=utcnow()))
        if submitted + 1 == len(interview.questions):
            interview.status = 'completed'
            interview.completed_at = utcnow()
        session.flush()
        session.expire_all()
        return interview_dict(load_interview(session, sid, user['id']))


@app.post('/api/interviews/{sid}/evaluate')
async def evaluate(sid: int, user=Depends(current_user)):
    with db() as session:
        interview = load_interview(session, sid, user['id'])
        if interview.status != 'completed':
            raise HTTPException(400, 'Answer all five questions first.')
        if interview.report is not None:
            return interview_dict(interview)
        payload = {'role': interview.role, 'difficulty': interview.difficulty,
                   'interview_type': interview.interview_type,
                   'questions': [q.prompt for q in interview.questions],
                   'answers': [q.answer.answer_text for q in interview.questions]}
    if user['id'] in busy_users:
        raise HTTPException(409, 'An AI request is already running. Please wait.')
    limit(('ai-evaluate', user['id']), 5, 300)
    busy_users.add(user['id'])
    try:
        report = await ai.evaluate_interview(payload)      # validates + computes all scores
        cfg = configuration_status()
        with db() as session:
            interview = load_interview(session, sid, user['id'], for_update=True)
            if interview.report is None:                   # second tab may have finished first
                interview.overall_score = report['overall_score']
                interview.status = 'completed'
                interview.completed_at = interview.completed_at or utcnow()
                session.add(InterviewReport(
                    interview_id=interview.id, overall_score=report['overall_score'],
                    relevance_avg=report['rubric']['relevance'], correctness_avg=report['rubric']['correctness'],
                    completeness_avg=report['rubric']['completeness'], clarity_avg=report['rubric']['clarity'],
                    summary=report['summary'], next_steps=report['next_steps'],
                    disclaimer=report['disclaimer'], provider=cfg['provider'], model=ai.used_model.get() or cfg['model'],
                    generated_at=utcnow()))
                for item in report['evaluations']:
                    question = interview.questions[item['question_index']]
                    if question.answer is None:
                        continue
                    evaluation = Evaluation(answer_id=question.answer.id, score=item['score'],
                                            feedback=item['feedback'], strengths=item['strengths'],
                                            improvements=item['improvements'],
                                            suggested_answer=item['suggested_answer'], created_at=utcnow())
                    session.add(evaluation)
                    session.flush()
                    for name in CRITERIA:
                        session.add(EvaluationCriterion(evaluation_id=evaluation.id, criterion=name,
                                                        score=item['rubric'][name]))
                session.flush()
            session.expire_all()
            return interview_dict(load_interview(session, sid, user['id']))
    finally:
        busy_users.discard(user['id'])


@app.delete('/api/interviews/{sid}')
def delete(sid: int, user=Depends(current_user)):
    with db() as session:
        load_interview(session, sid, user['id'])           # 404 for someone else's session
        session.query(Interview).filter(Interview.id == sid, Interview.user_id == user['id']).delete()
    return {'deleted': True}


app.mount('/static', StaticFiles(directory=ROOT / 'frontend'), name='static')


@app.get('/')
def index():
    return FileResponse(ROOT / 'frontend' / 'index.html')
