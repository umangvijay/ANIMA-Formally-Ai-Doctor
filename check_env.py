"""
Check if .env file and API keys are properly configured
"""

import os
from pathlib import Path
from dotenv import load_dotenv

print("="*60)
print("AI Doctor - Environment Configuration Check")
print("="*60)

# Check current directory
current_dir = Path(__file__).parent
print(f"\n📁 Current directory: {current_dir}")

# Check for .env file
env_file = current_dir / '.env'
print(f"\n🔍 Checking for .env file at: {env_file}")

if env_file.exists():
    print("✅ .env file exists!")
    
    # Load the .env file
    load_dotenv(env_file, override=True)
    print("✅ .env file loaded!")
    
    # Check each key
    print("\n📝 Checking API Keys:")
    print("-" * 40)
    
    # Check GEMINI_API_KEY
    gemini_key = os.getenv('GEMINI_API_KEY')
    if gemini_key:
        if gemini_key == 'your_gemini_api_key_here' or gemini_key == 'your_actual_gemini_key_here':
            print("⚠️ GEMINI_API_KEY is still a placeholder! Please add your actual key.")
        else:
            print(f"✅ GEMINI_API_KEY is set: ***{gemini_key[-8:]}")
    else:
        print("❌ GEMINI_API_KEY not found in .env file")
    
    # Check HF_TOKEN
    hf_token = os.getenv('HF_TOKEN')
    if hf_token:
        if hf_token == 'your_huggingface_token_here' or hf_token == 'your_actual_huggingface_token_here':
            print("⚠️ HF_TOKEN is still a placeholder! Please add your actual token.")
        else:
            print(f"✅ HF_TOKEN is set: ***{hf_token[-8:]}")
    else:
        print("❌ HF_TOKEN not found in .env file")
    
    # Show other variables
    print("\n📝 Other Configuration:")
    print("-" * 40)
    print(f"API_URL: {os.getenv('API_URL', 'Not set')}")
    print(f"DB_PATH: {os.getenv('DB_PATH', 'Not set')}")
    
    # Read .env file content to check format
    print("\n📄 .env file content check:")
    print("-" * 40)
    with open(env_file, 'r') as f:
        lines = f.readlines()
        for line in lines[:10]:  # Show first 10 lines
            line = line.strip()
            if line and not line.startswith('#'):
                if '=' in line:
                    key = line.split('=')[0]
                    print(f"Found key: {key}")
                    
else:
    print("❌ .env file NOT found!")
    print("\n📝 To fix this:")
    print("1. Create a file named '.env' (not .env.txt!) in this directory")
    print("2. Add your API keys like this:")
    print("   GEMINI_API_KEY=your_actual_key_here")
    print("   HF_TOKEN=your_actual_token_here")
    
print("\n" + "="*60)
print("Check complete!")
print("="*60)