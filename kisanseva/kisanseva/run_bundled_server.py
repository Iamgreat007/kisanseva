import os
import sys
import shutil

# Critical PyInstaller bootstrapping
if getattr(sys, 'frozen', False):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kisanseva.settings")
    base_dir = sys._MEIPASS
    exe_dir = os.path.dirname(sys.executable)
    
    # Handle the database seeding
    db_source = os.path.join(base_dir, 'db.sqlite3')
    db_dest = os.path.join(exe_dir, 'db.sqlite3')
    
    if not os.path.exists(db_dest) and os.path.exists(db_source):
        print("First launch detected. Initializing fresh database...")
        shutil.copy2(db_source, db_dest)
else:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "kisanseva.settings")

import django
from werkzeug.serving import run_simple
from kisanseva.wsgi import application

def main():
    print("Setting up Django environment...")
    django.setup()
    
    # Check if a port was provided as an argument, otherwise use 8000
    port = int(os.environ.get('PORT', 8000))
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
        
    print(f"\n=======================================================")
    print(f"KisanSeva Production Server is running (HTTPS)!")
    print(f"Access it securely at: https://0.0.0.0:{port}")
    print(f"=======================================================\n")
    
    # Use Werkzeug with adhoc SSL context for HTTPS compliance
    run_simple('0.0.0.0', port, application, ssl_context='adhoc', threaded=True)

if __name__ == '__main__':
    main()
