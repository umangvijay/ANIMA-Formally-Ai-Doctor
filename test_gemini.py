"""
Test script to check Gemini 2.5 Flash
"""
import os
from dotenv import load_dotenv
import google.generativeai as genai

load_dotenv(override=True)

gemini_key = os.getenv('GEMINI_API_KEY')
print(f"API Key found: {'Yes' if gemini_key else 'No'}")

if gemini_key:
    genai.configure(api_key=gemini_key)
    
    # Test gemini-2.5-flash (latest model)
    print("\n--- Testing gemini-2.5-flash ---")
    try:
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        response = model.generate_content("What are the symptoms of kidney stones? Answer briefly.")
        print(f"[SUCCESS] Response:\n{response.text[:500]}")
    except Exception as e:
        print(f"[ERROR] {e}")
        
        # Try fallback
        print("\n--- Trying gemini-2.0-flash-lite ---")
        try:
            model = genai.GenerativeModel('models/gemini-2.0-flash-lite')
            response = model.generate_content("What are the symptoms of kidney stones? Answer briefly.")
            print(f"[SUCCESS] Response:\n{response.text[:500]}")
        except Exception as e2:
            print(f"[ERROR] {e2}")
else:
    print("No GEMINI_API_KEY found")
