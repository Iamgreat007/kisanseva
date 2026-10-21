import webview
webview.settings['IGNORE_SSL_ERRORS'] = True
import time
import socket

def check_server(host, port):
    """Check if the server is running."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect((host, port))
        s.close()
        return True
    except:
        return False

if __name__ == '__main__':
    print("Waiting for local Kisan Seva Server to boot on port 8000...")
    while not check_server("127.0.0.1", 8000):
        time.sleep(1)
    webview.create_window('Distribution Setu (PC Client)', 'https://127.0.0.1:8000/language-select/?next=/agent/login/', width=1280, height=800)
    webview.start()

