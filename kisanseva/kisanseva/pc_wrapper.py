import webview
webview.settings['IGNORE_SSL_ERRORS'] = True
import sys
import os

def main():
    # Detect running context based on executable name
    exe_name = os.path.basename(sys.executable).lower()
    
    if 'fasalsetu' in exe_name or 'fasal' in exe_name:
        url = 'https://127.0.0.1:8000/language-select/?next=/farmer/login/'
        title = "FasalSetu - Farmer Portal"
    elif 'distribution' in exe_name:
        url = 'https://127.0.0.1:8000/language-select/?next=/agent/login/'
        title = "DistributionSeva - Agent Portal"
    else:
        # Fallback for raw command line execution
        app_type = sys.argv[1] if len(sys.argv) > 1 else 'FasalSetu'
        if 'distribution' in app_type.lower():
            url = 'https://127.0.0.1:8000/language-select/?next=/agent/login/'
            title = "DistributionSeva - Agent Portal"
        else:
            url = 'https://127.0.0.1:8000/language-select/?next=/farmer/login/'
            title = "FasalSetu - Farmer Portal"
    
    # Create a borderless, modern webview window matching the app aspect ratio
    window = webview.create_window(title, url, width=450, height=800, resizable=False)
    webview.start()

if __name__ == '__main__':
    main()

