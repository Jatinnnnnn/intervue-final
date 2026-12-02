"""Run locally: python check_setup.py [--live]. Never prints the API key.

Checks three things in order: (1) .env AI provider settings, (2) the SQLite
database and its tables, (3) with --live, one small real request to the provider.
"""
import asyncio
import sys

from fastapi import HTTPException
from sqlalchemy import func

from app.ai import call_model
from app.config import ROOT, configuration_status, database_status, fallback_models, provider_config
from app.database import SessionLocal, check_connection, init_db
from app.models import Evaluation, Interview, Question, Resume, User

cfg = configuration_status()
info = database_status()
print('Python:', sys.version.split()[0])
print('.env found:', (ROOT / '.env').exists())
print('Provider:', cfg['provider'])
print('Model:', cfg['model'] or '(missing)')
if cfg['provider'] == 'openrouter':
    print('Backup models:', ', '.join(fallback_models()) or '(none)')
print('Key + model present:', cfg['configured'])
print('Database:', info['summary'], f"({info['kind']})")

# ---------------------------------------------------------------- 1. database
try:
    check_connection()
    tables = init_db()
    with SessionLocal() as session:
        counts = {'users': session.query(func.count(User.id)).scalar(),
                  'resumes': session.query(func.count(Resume.id)).scalar(),
                  'interviews': session.query(func.count(Interview.id)).scalar(),
                  'questions': session.query(func.count(Question.id)).scalar(),
                  'evaluations': session.query(func.count(Evaluation.id)).scalar()}
    size = f'{ROOT.joinpath(info["name"]).stat().st_size / 1024:.0f} KB' if (ROOT / info['name']).exists() else 'new file'
    print(f'Connection OK. Tables ({len(tables)}):', ', '.join(tables))
    print(f'File: {ROOT / info["name"]}  ({size})')
    print('Rows now:', ', '.join(f'{name}={value}' for name, value in counts.items()))
except Exception as exc:
    print('\nDATABASE PROBLEM:', type(exc).__name__, str(exc)[:220])
    print('The database is a single local file. Delete a corrupt file (or restore your backup)')
    print('and start the app again: tables are recreated automatically.')
    sys.exit(1)

# ------------------------------------------------------------------- 2. AI key
if not cfg['configured']:
    print('NEXT: Fill provider, API key and exact model ID in .env. See SETUP_HINGLISH.md.')
    sys.exit(1)

# -------------------------------------------- 2b. model still exists? (OpenRouter)
# Free models are removed or renamed without notice. A missing ID gives HTTP 404 in the app.
if cfg['provider'] == 'openrouter':
    wanted = [cfg['model'], *fallback_models()]
    try:
        import httpx
        catalogue = {m['id'] for m in httpx.get('https://openrouter.ai/api/v1/models', timeout=30).json().get('data', [])}
        missing = [m for m in wanted if m not in catalogue]
        if missing:
            print('\nMODEL PROBLEM: not in the OpenRouter catalogue right now:', ', '.join(missing))
            print('Run: python list_models.py  -> paste a listed model ID into .env -> restart the server.')
            sys.exit(1)
        print('Model IDs found in the OpenRouter catalogue:', ', '.join(wanted))
    except Exception as exc:
        print(f'Could not verify the model catalogue ({type(exc).__name__}). Check internet; continuing.')

if cfg['provider'] == 'openrouter' and cfg['model'].endswith(':free'):
    try:
        import httpx
        response = httpx.get('https://openrouter.ai/api/v1/key',
                             headers={'Authorization': 'Bearer ' + provider_config()[1]}, timeout=30)
        quota = response.json().get('data', {}).get('free_model_daily_requests') or {}
        print('Free-model requests today:', quota.get('used', '?'), 'used /', quota.get('limit', '?'), 'allowed;',
              quota.get('remaining', '?'), 'remaining (resets at UTC midnight = 5:30 AM IST)')
        print('Note: one interview = 2 requests (questions + feedback), plus 1 per retry.')
    except Exception as exc:
        # Cosmetic only: the app never calls this endpoint, so this warning is safe to ignore.
        print(f'Could not read OpenRouter quota ({type(exc).__name__}). Network hiccup or endpoint blocked;'
              ' safe to ignore if --live succeeds.')

# ------------------------------------------------------------- 3. live request
if '--live' in sys.argv:
    print('Making one small external request. Provider charges/quota may apply.')
    try:
        answer = asyncio.run(call_model('Return only the word READY.',
                                        {'task': 'Confirm this API connection by replying READY.'}))
        print('Provider returned text:', bool(answer and answer.strip()))
        print('Live connection succeeded. This does not validate interview feedback quality.')
    except HTTPException as exc:
        print('FAILED:', exc.detail)
        sys.exit(1)
else:
    print('Configuration presence check passed. To test actual access: python check_setup.py --live')
