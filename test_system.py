"""
Test script to verify AI Doctor system components
"""

import sys
from pathlib import Path
import os

def test_imports():
    """Test if all required modules can be imported"""
    print("Testing module imports...")
    
    modules = {
        'core_agents': ['VisionAgent', 'HistoryAgent', 'DiagnosticBrain'],
        'self_learning': ['SelfLearningDPO', 'ReinforcementLearningAdapter']
    }
    
    for module_name, classes in modules.items():
        try:
            module = __import__(module_name)
            for class_name in classes:
                if hasattr(module, class_name):
                    print(f"✅ {module_name}.{class_name}")
                else:
                    print(f"❌ {module_name}.{class_name} not found")
        except ImportError as e:
            print(f"❌ Failed to import {module_name}: {e}")
    
    print("\nTesting external dependencies...")
    dependencies = [
        'streamlit',
        'fastapi',
        'transformers',
        'chromadb',
        'PIL',
        'PyPDF2',
        'plotly',
        'pandas'
    ]
    
    for dep in dependencies:
        try:
            __import__(dep)
            print(f"✅ {dep}")
        except ImportError:
            print(f"❌ {dep} - Please install with: pip install {dep}")

def test_api_keys():
    """Check if API keys are configured"""
    print("\nChecking API keys...")
    
    hf_token = os.getenv('HF_TOKEN')
    gemini_key = os.getenv('GEMINI_API_KEY')
    
    if hf_token:
        print(f"✅ Hugging Face Token: {'*' * 10}{hf_token[-4:]}")
    else:
        print("⚠️  Hugging Face Token not set (optional but recommended)")
    
    if gemini_key:
        print(f"✅ Gemini API Key: {'*' * 10}{gemini_key[-4:]}")
    else:
        print("⚠️  Gemini API Key not set (optional but recommended)")
    
    if not hf_token and not gemini_key:
        print("\n📝 To set API keys:")
        print("1. Create a .env file in this directory")
        print("2. Add your keys:")
        print("   HF_TOKEN=your_token_here")
        print("   GEMINI_API_KEY=your_key_here")

def test_basic_functionality():
    """Test basic functionality of core components"""
    print("\nTesting basic functionality...")
    
    try:
        # Test DiagnosticBrain
        from core_agents import DiagnosticBrain
        brain = DiagnosticBrain()
        
        # Test with sample symptoms
        result = brain.diagnose(
            symptoms="I have a headache and mild fever",
            image_analysis=None,
            patient_history=None
        )
        
        if result and 'diagnosis' in result:
            print("✅ DiagnosticBrain working")
        else:
            print("⚠️  DiagnosticBrain returned unexpected result")
        
    except Exception as e:
        print(f"❌ Error testing DiagnosticBrain: {e}")
    
    try:
        # Test HistoryAgent
        from core_agents import HistoryAgent
        history = HistoryAgent()
        print("✅ HistoryAgent initialized")
        
    except Exception as e:
        print(f"❌ Error testing HistoryAgent: {e}")
    
    try:
        # Test SelfLearning
        from self_learning import SelfLearningDPO
        learning = SelfLearningDPO()
        print("✅ SelfLearningDPO initialized")
        
    except Exception as e:
        print(f"❌ Error testing SelfLearningDPO: {e}")

def test_directories():
    """Check if required directories exist"""
    print("\nChecking directories...")
    
    dirs = ['patient_db', 'feedback_data', 'checkpoints']
    
    for dir_name in dirs:
        dir_path = Path(dir_name)
        if dir_path.exists():
            print(f"✅ {dir_name}/ exists")
        else:
            dir_path.mkdir(exist_ok=True)
            print(f"📁 Created {dir_name}/")

def main():
    print("""
    ╔══════════════════════════════════════════╗
    ║     AI Doctor System Test Suite          ║
    ╚══════════════════════════════════════════╝
    """)
    
    # Run tests
    test_imports()
    test_api_keys()
    test_directories()
    test_basic_functionality()
    
    print("\n" + "="*50)
    print("Test complete!")
    print("\nTo start the application, run:")
    print("  python run.py")
    print("\nOr use the platform-specific scripts:")
    print("  Windows: start_windows.bat")
    print("  Linux/Mac: ./start_linux.sh")

if __name__ == "__main__":
    main()