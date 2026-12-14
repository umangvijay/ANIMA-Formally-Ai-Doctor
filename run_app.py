"""
Unified launcher for AI Doctor application
Combines all functionality from previous run scripts
"""

import os
import sys
import subprocess
import time
import webbrowser
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
current_dir = Path(__file__).parent
env_file = current_dir / '.env'

print("""
============================================================
         AI DOCTOR - Medical Assistant v2.0
============================================================
    Advanced Medical AI with Deep Learning & Login
         Powered by Meditron-7B & Gemini Pro
============================================================
""")

# Load and check environment
if env_file.exists():
    print(f"[OK] Loading environment from: {env_file}")
    load_dotenv(env_file, override=True)
    
    # Check API keys
    if os.getenv('GEMINI_API_KEY'):
        key = os.getenv('GEMINI_API_KEY')
        if 'your' not in key.lower():
            print(f"[OK] GEMINI_API_KEY loaded: {'*' * 30}{key[-4:]}")
        else:
            print("[!] GEMINI_API_KEY is still placeholder - please add your actual key")
    else:
        print("[!] GEMINI_API_KEY not found")
    
    if os.getenv('HF_TOKEN'):
        token = os.getenv('HF_TOKEN')
        if 'your' not in token.lower():
            print(f"[OK] HF_TOKEN loaded: {'*' * 30}{token[-4:]}")
        else:
            print("[!] HF_TOKEN is still placeholder - please add your actual token")
    else:
        print("[!] HF_TOKEN not found")
else:
    print(f"[!] No .env file found at: {env_file}")
    print("Creating template .env file...")
    
    template_content = """# AI Doctor Environment Variables
GEMINI_API_KEY=your_gemini_api_key_here
HF_TOKEN=your_huggingface_token_here
API_URL=http://localhost:8000
DB_PATH=./patient_db
COLLECTION_NAME=patient_history
"""
    with open(env_file, 'w') as f:
        f.write(template_content)
    print(f"✅ Template .env created. Please add your API keys and restart.")

print("\nSystem Information:")
print(f"   Working Directory: {current_dir}")
print(f"   Python Version: {sys.version.split()[0]}")

# Check for Meditron dataset
meditron_path = current_dir / 'meditron'
if meditron_path.exists():
    print(f"[OK] Meditron dataset found at: {meditron_path}")
else:
    print("[!] Meditron dataset not found - some features may be limited")

# Data storage information
print("\nData Storage Locations:")
print("   - Users: ./users_db/")
print("   - Medical Data: ./ai_doctor_data/")
print("   - ChromaDB: ./patient_db/")
print("   - Feedback: ./feedback_data/")

# Check dependencies
print("\nChecking dependencies...")
try:
    import streamlit
    print("[OK] Streamlit installed")
except ImportError:
    print("[X] Streamlit not installed - run: pip install streamlit")
    sys.exit(1)

try:
    import fastapi
    print("[OK] FastAPI installed")
except ImportError:
    print("[X] FastAPI not installed - run: pip install fastapi")
    sys.exit(1)

# Create demo account
print("\nSetting up demo account...")
try:
    from user_auth import UserAuthSystem
    auth = UserAuthSystem()
    result = auth.create_user("demo", "demo123", "demo@example.com", "Demo User")
    if result["success"]:
        print("[OK] Demo account ready (username: demo, password: demo123)")
    else:
        print("[i] Demo account already exists")
except Exception as e:
    print(f"[!] Could not create demo account: {e}")

# Start services
print("\nStarting services...")

try:
    # Start backend API
    print("Starting Backend API...")
    
    # Check which API file to use
    if (current_dir / 'api_simple.py').exists():
        api_file = "api_simple.py"
        print("Using simplified API backend")
    else:
        api_file = "api.py"
        print("Using full API backend")
    
    backend = subprocess.Popen(
        [sys.executable, api_file],
        cwd=current_dir,
        env=os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,  # Combine stderr with stdout
        universal_newlines=True,
        bufsize=1
    )
    
    print("Waiting for backend to initialize...")
    
    # Check if backend started successfully
    for i in range(10):
        time.sleep(1)
        if backend.poll() is not None:
            print("\n[X] Backend failed to start!")
            # Try to get error output
            output, _ = backend.communicate(timeout=1)
            if output:
                print("Error details:", output)
            print("\nTrying to start backend directly...")
            
            # Try running the API directly in this process
            print("Starting embedded backend...")
            import threading
            def run_backend():
                try:
                    if (current_dir / 'api_simple.py').exists():
                        exec(open(current_dir / 'api_simple.py').read())
                    else:
                        exec(open(current_dir / 'api.py').read())
                except Exception as e:
                    print(f"Backend error: {e}")
            
            backend_thread = threading.Thread(target=run_backend, daemon=True)
            backend_thread.start()
            time.sleep(3)
            break
        
        # Try to connect to backend
        try:
            import requests
            response = requests.get("http://localhost:8000/", timeout=1)
            if response.status_code == 200:
                print("[OK] Backend is running!")
                break
        except:
            if i == 9:
                print("[!] Backend may not be responding, but continuing anyway...")
            continue
    
    # Start frontend with fixed app
    print("Starting Frontend (with login system)...")
    
    # Check if we should use app_fixed.py or app.py - use FULL PATH
    if (current_dir / 'app_fixed.py').exists():
        app_file = str(current_dir / "app_fixed.py")
        port = "8502"
        print("Using app_fixed.py (with login system)")
    else:
        app_file = str(current_dir / "app.py")
        port = "8501"
        print("Using app.py (original)")
    
    print(f"App path: {app_file}")
    
    frontend = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", app_file,
         "--server.port", port,
         "--server.address", "localhost",
         "--server.headless", "true",
         "--theme.primaryColor", "#667eea",
         "--theme.backgroundColor", "#ffffff",
         "--theme.secondaryBackgroundColor", "#f0f2f6",
         "--theme.textColor", "#262730"],
        cwd=current_dir,
        env=os.environ.copy(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    print(f"Waiting for Streamlit to initialize on port {port}...")
    time.sleep(8)
    
    # Open browser
    url = f"http://localhost:{port}"
    print(f"\nOpening AI Doctor in your browser: {url}")
    
    try:
        webbrowser.open(url)
    except:
        print("Could not open browser automatically")
    
    print("\n" + "="*60)
    print("[OK] AI Doctor is running successfully!")
    print("="*60)
    print("\nAccess Points:")
    print(f"   - Frontend: {url}")
    print(f"   - Backend API: http://localhost:8000")
    print(f"   - API Documentation: http://localhost:8000/docs")
    
    print("\nLogin Credentials:")
    print("   - Username: demo")
    print("   - Password: demo123")
    
    print("\nMedical Disclaimer:")
    print("   This is for educational purposes only.")
    print("   Always consult qualified healthcare professionals.")
    
    print("\nTips:")
    print("   - If page doesn't load, wait 10 seconds and refresh")
    print("   - Check terminal for any error messages")
    print("   - Make sure ports 8000 and", port, "are not in use")
    
    print("\nPress Ctrl+C to stop the application")
    print("="*60)
    
    # Keep running
    while True:
        time.sleep(1)
        
        # Check if processes are still running
        if backend.poll() is not None:
            print("\n[!] Backend stopped unexpectedly")
            break
        if frontend.poll() is not None:
            print("\n[!] Frontend stopped unexpectedly")
            break
            
except KeyboardInterrupt:
    print("\n\nShutting down AI Doctor...")
    
except Exception as e:
    print(f"\n[X] Error: {e}")
    
finally:
    # Clean shutdown
    try:
        backend.terminate()
        frontend.terminate()
        time.sleep(2)
        backend.kill()
        frontend.kill()
    except:
        pass
    
    print("[OK] Application stopped successfully.")
    sys.exit(0)