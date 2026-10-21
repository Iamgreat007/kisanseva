import os
from werkzeug.serving import run_simple
from kisanseva.wsgi import application

if __name__ == '__main__':
    # Get the port from environment variables or default to 8000
    port = int(os.environ.get('PORT', 8000))
    print(f"Starting Werkzeug HTTPS production server on 0.0.0.0:{port}...")
    run_simple('0.0.0.0', port, application, ssl_context='adhoc', threaded=True)
