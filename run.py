import os
import sys
import subprocess
import webbrowser
import time
import threading

def print_banner():
    banner = r"""
      =======================================================
             __  ___  ____   _      _   ____   
            |  |/  / /    \ | |    | | /  _/   
            |  '  /  |  []  || |    | | \  \    
            |  .  \  |  /\  || |___ | | _\  \   
            |__|\__\ |__|__|_||_____||_||____/   
                                                
                 OFFLINE PERSONAL VOICE ASSISTANT
                    Dashboard: http://127.0.0.1:8000
      =======================================================
    """
    print(banner)

def install_dependencies():
    print("Verifying python dependencies in requirements.txt...")
    try:
        # Use current Python interpreter to ensure package installation in active environment
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
        ])
        print("Dependency verification complete.")
    except Exception as e:
        print(f"Warning: Failed to verify/install dependencies automatically: {e}")
        print("Please run: pip install -r requirements.txt")

def check_speech_model():
    print("Checking offline acoustic model...")
    # Invoke setup_model.py which will verify or download the model
    try:
        # Import main function directly from setup_model to avoid subprocess overhead
        import setup_model
        setup_model.main()
    except Exception as e:
        print(f"Error checking speech model: {e}")
        print("Attempting to run setup_model.py in subprocess...")
        subprocess.call([sys.executable, "setup_model.py"])

def open_browser_after_delay():
    time.sleep(2.5)  # Wait for uvicorn to bind to port and spin up
    print("\n[SYSTEM] Launching dashboard in your default browser...")
    webbrowser.open("http://127.0.0.1:8000")

def main():
    print_banner()
    
    # 1. Self install requirements if needed
    install_dependencies()
    
    # 2. Check and configure the Vosk model
    check_speech_model()
    
    # 3. Spin up web browser auto-opener thread
    browser_thread = threading.Thread(target=open_browser_after_delay, daemon=True)
    browser_thread.start()
    
    # 4. Start FastAPI server using uvicorn
    print("\n[SYSTEM] Starting telemetry server and speech processing service...")
    try:
        import uvicorn
        uvicorn.run("app.backend:app", host="127.0.0.1", port=8000, log_level="warning")
    except ImportError:
        print("Error: 'uvicorn' is not installed. Attempting to launch via python uvicorn module...")
        subprocess.call([
            sys.executable, "-m", "uvicorn", "app.backend:app", "--host", "127.0.0.1", "--port", "8000", "--log-level", "warning"
        ])
    except KeyboardInterrupt:
        print("\n[SYSTEM] Shutting down JARVIS Voice Assistant cleanly. Goodbye.")

if __name__ == "__main__":
    main()
