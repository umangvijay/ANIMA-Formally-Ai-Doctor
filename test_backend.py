"""
Test if backend can run
"""

print("Testing backend components...")

# Test basic imports
try:
    from fastapi import FastAPI
    print("✅ FastAPI imported")
except ImportError as e:
    print(f"❌ FastAPI import failed: {e}")

try:
    import uvicorn
    print("✅ Uvicorn imported")
except ImportError as e:
    print(f"❌ Uvicorn import failed: {e}")

# Test creating app
try:
    app = FastAPI()
    @app.get("/")
    def test():
        return {"status": "ok"}
    print("✅ FastAPI app created")
except Exception as e:
    print(f"❌ FastAPI app creation failed: {e}")

# Test problematic imports from api.py
print("\nTesting api.py imports...")

try:
    from core_agents import VisionAgent, HistoryAgent, DiagnosticBrain
    print("✅ Core agents imported")
except Exception as e:
    print(f"❌ Core agents import failed: {e}")
    print("   This is likely why api.py crashes!")

try:
    from self_learning import SelfLearningDPO
    print("✅ Self learning imported")
except Exception as e:
    print(f"❌ Self learning import failed: {e}")

print("\n" + "="*50)
print("Diagnosis:")
if "❌" in locals():
    print("The backend is failing because of import errors.")
    print("Use api_simple.py instead of api.py")
else:
    print("All imports successful!")
    
print("\nTo fix, run:")
print("python run_all_in_one.py")