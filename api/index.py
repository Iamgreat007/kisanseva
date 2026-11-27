import os
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DJANGO_PROJECT_DIR = ROOT_DIR / 'kisanseva' / 'kisanseva'
MSP_BACKEND_DIR = ROOT_DIR / 'MSP' / 'kisanseva_backend'

for p in (str(DJANGO_PROJECT_DIR), str(MSP_BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'kisanseva.settings')

import django  # noqa: E402
from django.core.wsgi import get_wsgi_application  # noqa: E402

app = get_wsgi_application()
application = app

# Zero-config Vercel preview fallback: if deployed without DATABASE_URL,
# initialize ephemeral /tmp/db.sqlite3 schema once per cold start so routes boot cleanly.
if (os.environ.get('VERCEL') or os.environ.get('VERCEL_ENV')) and not os.environ.get('DATABASE_URL'):
    marker = Path('/tmp/.kisanseva_migrated')
    if not marker.exists():
        try:
            from django.core.management import call_command
            call_command('migrate', '--noinput', verbosity=0)
            marker.write_text('ok', encoding='utf-8')
        except Exception:
            pass
