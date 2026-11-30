"""
Django settings for kisanseva project.

Unified, cloud-native configuration serving both:
1. FasalSetu & DistributionSeva (Subsidized Fertilizer / Urea Distribution)
2. KisanSeva MSP (MSP Crop Procurement & Direct Benefit Transfer)

High-scale ready for Kubernetes horizontal autoscaling & Vercel deployment:
- Supports PostgreSQL via DATABASE_URL with persistent connection pooling
- Supports Redis distributed cache & sessions via REDIS_URL
- Supports WhiteNoise static delivery & reverse-proxy TLS termination
"""

import importlib.util
import mimetypes
import os
import sys
import urllib.parse
from decimal import Decimal
from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys._MEIPASS)
    DB_DIR = Path(os.path.dirname(sys.executable))
    FROZEN_TEMPLATE_DIR = BASE_DIR / 'KisanSevaAPP' / 'templates'
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
    DB_DIR = BASE_DIR
    FROZEN_TEMPLATE_DIR = None

# Add MSP backend directory to sys.path so the 'procurement' app can be imported directly
MSP_ROOT_DIR = BASE_DIR.parent.parent / 'MSP'
MSP_BACKEND_DIR = MSP_ROOT_DIR / 'kisanseva_backend'
if MSP_BACKEND_DIR.exists() and str(MSP_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(MSP_BACKEND_DIR))

# Load local .env / .env.local (e.g. pulled by `neon deploy`) without overriding platform env vars
if not (os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV')):
    for _env_file in (BASE_DIR.parent.parent / '.env.local', BASE_DIR.parent.parent / '.env'):
        if _env_file.is_file():
            try:
                for _line in _env_file.read_text(encoding='utf-8').splitlines():
                    _line = _line.strip()
                    if not _line or _line.startswith('#') or '=' not in _line:
                        continue
                    _k, _v = _line.split('=', 1)
                    _k = _k.strip()
                    _v = _v.strip().strip('"').strip("'")
                    if _k and _k not in os.environ:
                        os.environ[_k] = _v
            except Exception:
                pass

SECRET_KEY = os.environ.get('SECRET_KEY', 'django-insecure-dyxxl=&ydlqe2qsa3+@yr1_$!vbs*n-cxllh+u#&5g=^%p_)yo')
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Session Security & Timeout (15 minutes = 900 seconds)
SESSION_COOKIE_AGE = int(os.environ.get('SESSION_COOKIE_AGE', '900'))
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

IS_VERCEL = bool(os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV'))
DEBUG = os.environ.get('DEBUG', 'False' if IS_VERCEL else 'True').lower() in ('true', '1', 'yes')

ALLOWED_HOSTS = [
    h.strip() for h in os.environ.get('ALLOWED_HOSTS', '*').split(',') if h.strip()
]
if IS_VERCEL and '*' not in ALLOWED_HOSTS and '.vercel.app' not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append('.vercel.app')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'KisanSevaAPP',
    'procurement',
]

if importlib.util.find_spec('sslserver') is not None:
    INSTALLED_APPS.insert(0, 'sslserver')
if importlib.util.find_spec('rest_framework') is not None:
    INSTALLED_APPS.append('rest_framework')
if importlib.util.find_spec('corsheaders') is not None:
    INSTALLED_APPS.append('corsheaders')

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.locale.LocaleMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'KisanSevaAPP.middleware.SecurityMiddleware',
]

if importlib.util.find_spec('whitenoise') is not None:
    MIDDLEWARE.insert(1, 'whitenoise.middleware.WhiteNoiseMiddleware')
if importlib.util.find_spec('corsheaders') is not None:
    MIDDLEWARE.insert(0, 'corsheaders.middleware.CorsMiddleware')

# Security Headers (Defense in Depth)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'SAMEORIGIN'

# Reverse-Proxy / Kubernetes Ingress / Vercel Edge TLS Forwarding
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = os.environ.get('USE_X_FORWARDED_HOST', 'True').lower() in ('true', '1', 'yes')

ROOT_URLCONF = 'kisanseva.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [FROZEN_TEMPLATE_DIR] if FROZEN_TEMPLATE_DIR else [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.template.context_processors.i18n',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'KisanSevaAPP.i18n.translations_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'kisanseva.wsgi.application'


def _parse_database_url(url: str) -> dict:
    parsed = urllib.parse.urlparse(url)
    scheme = parsed.scheme.lower()
    if scheme in ('postgres', 'postgresql', 'pgsql'):
        query = urllib.parse.parse_qs(parsed.query)
        options = {}
        for opt_key in ('sslmode', 'channel_binding', 'connect_timeout'):
            if opt_key in query and query[opt_key]:
                options[opt_key] = query[opt_key][0]
        # On Vercel serverless + Neon PgBouncer pooler, default CONN_MAX_AGE=0 prevents stale frozen sockets
        default_conn_age = '0' if IS_VERCEL else '60'
        return {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': parsed.path.lstrip('/'),
            'USER': urllib.parse.unquote(parsed.username or ''),
            'PASSWORD': urllib.parse.unquote(parsed.password or ''),
            'HOST': parsed.hostname or 'localhost',
            'PORT': str(parsed.port or 5432),
            'CONN_MAX_AGE': int(os.environ.get('DB_CONN_MAX_AGE', default_conn_age)),
            'CONN_HEALTH_CHECKS': True,
            'OPTIONS': options,
        }
    return {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': parsed.path or str(DB_DIR / 'db.sqlite3'),
        'OPTIONS': {'timeout': 20},
    }


IS_TEST_RUN = 'test' in sys.argv
DATABASE_URL = '' if IS_TEST_RUN else os.environ.get('DATABASE_URL', '').strip()
if DATABASE_URL:
    DATABASES = {'default': _parse_database_url(DATABASE_URL)}
else:
    sqlite_path = Path('/tmp/db.sqlite3') if IS_VERCEL else (DB_DIR / 'db.sqlite3')
    if IS_VERCEL and not sqlite_path.exists() and (DB_DIR / 'db.sqlite3').exists():
        import shutil
        try:
            shutil.copy2(DB_DIR / 'db.sqlite3', sqlite_path)
        except Exception:
            sqlite_path = DB_DIR / 'db.sqlite3'
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': sqlite_path,
            'OPTIONS': {'timeout': 20},
        }
    }

# Distributed Caching & Session Store for Lakhs of Concurrent Users (Kubernetes / Redis)
REDIS_URL = os.environ.get('REDIS_URL', '').strip()
if REDIS_URL:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.redis.RedisCache',
            'LOCATION': REDIS_URL,
            'TIMEOUT': 300,
            'KEY_PREFIX': 'kisanseva',
        }
    }
    SESSION_ENGINE = 'django.contrib.sessions.backends.cached_db'
else:
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'kisanseva-local-cache',
        }
    }
    SESSION_ENGINE = 'django.contrib.sessions.backends.db'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en'

from django.utils.translation import gettext_lazy as _

LANGUAGES = [
    ('en', _('English')),
    ('hi', _('Hindi')),
]

LOCALE_PATHS = [
    BASE_DIR / 'locale',
]

TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

# Login Settings
LOGIN_URL = '/erp/login/'
LOGIN_REDIRECT_URL = '/erp/dashboard/'

mimetypes.add_type("application/javascript", ".js", True)
mimetypes.add_type("text/javascript", ".js", True)
mimetypes.add_type("text/css", ".css", True)

STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
LANGUAGE_COOKIE_NAME = 'django_language'
LANGUAGE_COOKIE_SAMESITE = 'Lax'
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # 5 MB request payload cap

FRONTEND_DIST = MSP_ROOT_DIR / 'kisanseva_frontend' / 'dist'
FRONTEND_ASSETS_DIR = FRONTEND_DIST / 'assets'

STATICFILES_DIRS = []
if FRONTEND_DIST.exists():
    STATICFILES_DIRS.append(FRONTEND_DIST)
if FRONTEND_ASSETS_DIR.exists():
    STATICFILES_DIRS.append(FRONTEND_ASSETS_DIR)

if importlib.util.find_spec('whitenoise') is not None:
    STORAGES = {
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
        'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage'},
    }

_vercel_origins = []
for _env_host in (os.environ.get('VERCEL_URL', ''), os.environ.get('VERCEL_PROJECT_PRODUCTION_URL', '')):
    _h = _env_host.strip().replace('https://', '').replace('http://', '').rstrip('/')
    if _h:
        _vercel_origins.append(f'https://{_h}')

CORS_ALLOW_ALL_ORIGINS = os.environ.get('CORS_ALLOW_ALL_ORIGINS', 'False').lower() in ('true', '1', 'yes')
CORS_ALLOW_CREDENTIALS = True
_extra_origins = [o.strip() for o in os.environ.get('CORS_ALLOWED_ORIGINS', '').split(',') if o.strip()]
CORS_ALLOWED_ORIGINS = [
    'http://localhost:8000',
    'http://127.0.0.1:8000',
    'http://localhost:5173',
    'http://127.0.0.1:5173',
    'http://localhost:3000',
    'http://127.0.0.1:3000',
    *_vercel_origins,
    *_extra_origins,
]

_extra_csrf = [o.strip() for o in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]
CSRF_TRUSTED_ORIGINS = [
    'http://localhost:8000',
    'http://127.0.0.1:8000',
    'https://*.vercel.app',
    *_vercel_origins,
    *_extra_csrf,
]

REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.PageNumberPagination',
    'PAGE_SIZE': 50,
    'DEFAULT_THROTTLE_CLASSES': [
        'rest_framework.throttling.AnonRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
        'rest_framework.throttling.ScopedRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'anon': os.environ.get('THROTTLE_ANON', '600/min'),
        'user': os.environ.get('THROTTLE_USER', '1200/min'),
        'auth': os.environ.get('THROTTLE_AUTH', '60/min'),
    },
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ] if not DEBUG else [
        'rest_framework.renderers.JSONRenderer',
        'rest_framework.renderers.BrowsableAPIRenderer',
    ],
}

# MSP Procurement Business Logic Configuration
HOLD_TIMEOUT_MINUTES = 10
CANCELLATION_CUTOFF_DAYS = 2
QR_TOKEN_GRACE_MINUTES = 60
DEFAULT_FAMILY_MAX_CAP = Decimal('150.00')
THROUGHPUT_HIGH_PCT = 0.70
THROUGHPUT_HIGH_TIME_PCT = 0.50
THROUGHPUT_SLOW_PCT = 0.30
COLD_START_MIN_SAMPLE = 3
COLD_START_DEFAULT_MINUTES = 8.0

# HTTPS Compliance Settings
SECURE_SSL_REDIRECT = os.environ.get('SECURE_SSL_REDIRECT', 'False').lower() in ('true', '1', 'yes')
SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', 'True' if IS_VERCEL else 'False').lower() in ('true', '1', 'yes')
CSRF_COOKIE_SECURE = os.environ.get('CSRF_COOKIE_SECURE', 'True' if IS_VERCEL else 'False').lower() in ('true', '1', 'yes')
SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '0' if (DEBUG or not SECURE_SSL_REDIRECT) else '31536000'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG and SECURE_SSL_REDIRECT
SECURE_HSTS_PRELOAD = not DEBUG and SECURE_SSL_REDIRECT
