"""Local configuration. Provider credentials never leave the server for the browser."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')


def provider_config():
    provider = os.getenv('AI_PROVIDER', 'openrouter').strip().lower()
    prefix = 'GEMINI' if provider == 'gemini' else 'OPENROUTER'
    return provider, os.getenv(prefix + '_API_KEY', '').strip(), os.getenv(prefix + '_MODEL', '').strip()


def fallback_models():
    """Optional OpenRouter backup model IDs (comma separated in .env).

    OpenRouter tries them in order only when the main model errors (removed,
    rate-limited, down). Empty list = exactly one model, no fallback.
    """
    primary = provider_config()[2]
    result = []
    for item in os.getenv('OPENROUTER_FALLBACK_MODELS', '').split(','):
        item = item.strip()
        if item and item != primary and item not in result:
            result.append(item)
    return result


def _database_path():
    """SQLite file that holds every table. Relative paths stay inside the project folder."""
    path = Path(os.getenv('DATABASE_PATH', 'intervue.sqlite3').strip() or 'intervue.sqlite3')
    if not path.is_absolute():
        path = ROOT / path
    return path


DB_PATH = _database_path()
DATABASE_URL = 'sqlite:///' + DB_PATH.as_posix()


def database_status():
    """Safe summary for the UI and for check_setup.py."""
    return {'kind': 'sqlite', 'name': DB_PATH.name, 'host': str(DB_PATH.parent),
            'summary': f'SQLite file {DB_PATH.name}'}


def configuration_status():
    provider, key, model = provider_config()
    status = {'provider': provider, 'model': model,
              'fallback_models': fallback_models() if provider == 'openrouter' else [],
              'configured': provider in ('openrouter', 'gemini') and bool(key and model)}
    status.update(database_status())
    return status


COOKIE_SECURE = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
COOKIE_SAMESITE = os.getenv('COOKIE_SAMESITE', 'strict').strip().lower()
if COOKIE_SAMESITE not in ('strict', 'lax', 'none'):
    COOKIE_SAMESITE = 'strict'
# Browsers only accept SameSite=None cookies when they are also Secure.
if COOKIE_SAMESITE == 'none':
    COOKIE_SECURE = True
SESSION_HOURS = max(1, min(168, int(os.getenv('SESSION_HOURS', '24'))))
AI_TIMEOUT = max(10, min(180, int(os.getenv('AI_TIMEOUT_SECONDS', '90'))))
ALLOWED_ORIGINS = {x.strip().rstrip('/') for x in os.getenv('ALLOWED_ORIGINS', '').split(',') if x.strip()}
