"""
All-in-One launcher for AI Doctor
Runs both backend and frontend in the same process
"""

import os
import sys
import threading
import time
import webbrowser
from pathlib import Path
from dotenv import load_dotenv

# Set up paths
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

# Load environment
env_file = current_dir / '.env'
if env_file.exists():
    load_dotenv(env_file, override=True)

print("""
============================================================
      AI DOCTOR - All-in-One Launcher
============================================================
""")

# Check environment
print("Checking environment...")
if os.getenv('GEMINI_API_KEY'):
    print("[OK] Gemini API key loaded")
else:
    print("[!] Gemini API key not found")

if os.getenv('HF_TOKEN'):
    print("[OK] HuggingFace token loaded") 
else:
    print("[!] HuggingFace token not found")

# Create demo account
print("\nSetting up demo account...")
try:
    from user_auth import UserAuthSystem
    auth = UserAuthSystem()
    result = auth.create_user("demo", "demo123", "demo@example.com", "Demo User")
    if result["success"]:
        print("[OK] Demo account created")
    else:
        print("[i] Demo account exists")
except Exception as e:
    print(f"[!] Auth system issue: {e}")

# Start backend in thread
print("\nStarting backend API...")
def run_backend():
    try:
        # Import and run FastAPI
        from api_simple import app
        import uvicorn
        
        uvicorn.run(app, host="127.0.0.1", port=8000, log_level="error")
    except ImportError:
        print("⚠️ api_simple.py not found, trying api.py...")
        try:
            from api import app
            import uvicorn
            uvicorn.run(app, host="127.0.0.1", port=8000, log_level="error")
        except Exception as e:
            print(f"❌ Backend failed: {e}")

backend_thread = threading.Thread(target=run_backend, daemon=True)
backend_thread.start()

# Wait for backend
print("Waiting for backend...")
time.sleep(3)

# Test backend
try:
    import requests
    response = requests.get("http://localhost:8000/")
    if response.status_code == 200:
        print("[OK] Backend is running!")
except:
    print("[!] Backend may not be responding")

# Start frontend
print("\nStarting frontend...")

# Determine which app to use - use FULL PATH
if (current_dir / 'app_fixed.py').exists():
    app_file = str(current_dir / "app_fixed.py")
    print(f"Using app_fixed.py (with login)")
else:
    app_file = str(current_dir / "app.py")
    print(f"Using app.py")

print(f"App path: {app_file}")

# Open browser
print("\nOpening browser...")
time.sleep(2)
webbrowser.open("http://localhost:8502")

print("\n" + "="*60)
print("[OK] AI Doctor is starting!")
print("="*60)
print("\nAccess at: http://localhost:8502")
print("Login: demo / demo123")
print("\nMedical Disclaimer:")
print("For educational purposes only.")
print("\nPress Ctrl+C to stop")
print("="*60 + "\n")

# Change to correct directory first
os.chdir(current_dir)

# Run Streamlit in main thread
import streamlit.web.cli as stcli
sys.argv = ["streamlit", "run", app_file, 
            "--server.port=8502",
            "--server.address=localhost",
            "--server.headless=true"]

try:
    stcli.main()
except KeyboardInterrupt:
    print("\n\n[OK] Stopped AI Doctor")
except Exception as e:
    print(f"\n[X] Error: {e}")
    print("\nTry running components separately:")
    print(f"Terminal 1: cd \"{current_dir}\" && python api_simple.py")
    print(f"Terminal 2: cd \"{current_dir}\" && streamlit run app_fixed.py --server.port 8502")