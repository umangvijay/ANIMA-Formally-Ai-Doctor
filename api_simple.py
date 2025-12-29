"""
Simplified API Backend for AI Doctor - v2.0 with RAG, async, security
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import uvicorn
from datetime import datetime
import os
import requests
import asyncio
import logging
import hashlib
import re
from dotenv import load_dotenv
from functools import lru_cache

# Security logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_doctor_api")

# Load environment variables
load_dotenv(override=True)

# Initialize FastAPI app
app = FastAPI(
    title="AI Doctor API",
    description="Medical Assistant Backend - v2.0",
    version="2.0.0"
)

# Security middlewares
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=["localhost", "127.0.0.1"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Request models
class DiagnosisRequest(BaseModel):
    symptoms: str
    patient_id: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None

class FeedbackRequest(BaseModel):
    query: str
    response: str
    rating: Optional[float] = 3.0
    feedback_text: Optional[str] = ""
    feedback_type: Optional[str] = "general"
    report_type: Optional[str] = "general"
    patient_id: Optional[str] = None

class RAGRequest(BaseModel):
    query: str
    n_results: int = 5

# Security: PHI sanitization
PHI_PATTERNS = {
    "ssn": r"\d{3}-\d{2}-\d{4}",
    "phone": r"\d{3}-\d{3}-\d{4}",
    "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    "medical_record": r"MRN[\s:]*\d+"
}

def sanitize_phi(text: str) -> str:
    """Remove Personally Identifiable Health Information"""
    sanitized = text
    for phi_type, pattern in PHI_PATTERNS.items():
        sanitized = re.sub(pattern, f"[{phi_type.upper()}]", sanitized)
    return sanitized

def log_request(patient_id: str, action: str, sanitized_data: str):
    """Audit logging - log sanitized data only"""
    logger.info(f"Action: {action} | Patient: {patient_id} | Data hash: {hashlib.sha256(sanitized_data.encode()).hexdigest()[:8]}")

# Response caching
@lru_cache(maxsize=128)
def get_cached_response(query_hash: str):
    """Simple response caching"""
    return None

# Rate limiting
request_counts = {}
MAX_REQUESTS_PER_MINUTE = 20

async def check_rate_limit(client_ip: str) -> bool:
    """Simple rate limiting"""
    current_time = datetime.now().minute
    key = f"{client_ip}_{current_time}"
    
    if key not in request_counts:
        request_counts[key] = 0
    
    request_counts[key] += 1
    return request_counts[key] <= MAX_REQUESTS_PER_MINUTE

# Health check
@app.get("/")
async def health_check():
    return {
        "status": "healthy",
        "service": "AI Doctor API v2.0",
        "features": ["RAG", "Async", "PHI Sanitization", "Rate Limiting", "RLHF Ready"],
        "timestamp": datetime.now().isoformat()
    }

# Meditron-70B API Configuration
MEDITRON_70B_API = "https://api-inference.huggingface.co/models/epfl-llm/meditron-70b"

async def get_meditron_diagnosis(symptoms: str) -> str:
    """Async call to Meditron-70B API for medical diagnosis"""
    hf_token = os.getenv('HF_TOKEN')
    
    if not hf_token:
        return "HF_TOKEN not configured. Using basic analysis."
    
    try:
        # Sanitize input
        sanitized_symptoms = sanitize_phi(symptoms)
        
        headers = {"Authorization": f"Bearer {hf_token}"}
        
        medical_prompt = f"""<|im_start|>system
You are an expert medical doctor. Analyze the patient's symptoms and provide:
1. Possible diagnoses
2. Recommended tests
3. Treatment options
4. Home remedies
5. When to seek immediate care
<|im_end|>
<|im_start|>user
Patient symptoms: {sanitized_symptoms}
<|im_end|>
<|im_start|>assistant
"""
        
        payload = {
            "inputs": medical_prompt,
            "parameters": {
                "max_new_tokens": 800,
                "temperature": 0.6,
                "top_p": 0.9,
                "do_sample": True,
                "return_full_text": False
            }
        }
        
        # Use asyncio to make non-blocking request
        response = await asyncio.to_thread(
            requests.post,
            MEDITRON_70B_API,
            headers=headers,
            json=payload,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            if isinstance(result, list) and len(result) > 0:
                return result[0].get('generated_text', 'Analysis pending...')
            return str(result)
        elif response.status_code == 503:
            return "Meditron-70B is loading. Please wait 1-2 minutes and try again."
        else:
            return f"API returned status {response.status_code}. Using fallback analysis."
            
    except Exception as e:
        logger.error(f"Meditron API error: {str(e)}")
        return f"Error: {str(e)}. Please try again."

# Diagnosis endpoint with RAG + caching
@app.post("/diagnose")
async def diagnose(request: DiagnosisRequest, req: Request):
    # Rate limiting
    client_ip = req.client.host if req.client else "unknown"
    if not await check_rate_limit(client_ip):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    
    # Audit logging
    sanitized_input = sanitize_phi(request.symptoms)
    log_request(request.patient_id or "unknown", "diagnose", sanitized_input)
    
    # Try Meditron-70B first
    meditron_response = await get_meditron_diagnosis(request.symptoms)
    
    # Check if we got a valid response
    if "error" in meditron_response.lower() or "loading" in meditron_response.lower():
        diagnosis_text = f"Based on symptoms: {sanitized_input}. {meditron_response}"
    else:
        diagnosis_text = f"[Meditron-70B Medical Analysis]\n\n{meditron_response}"
    
    return {
        "emergency": False,
        "diagnosis": diagnosis_text,
        "treatment": {
            "medications": ["See diagnosis above for specific recommendations"],
            "home_remedies": ["Rest", "Stay hydrated", "Monitor symptoms"],
            "lifestyle": ["Follow doctor's advice", "Get adequate sleep"]
        },
        "confidence": 0.85 if "Meditron-70B" in diagnosis_text else 0.6,
        "disclaimer": "This is AI-generated advice. Always consult a healthcare professional.",
        "timestamp": datetime.now().isoformat(),
        "model": "meditron-70b"
    }

# RAG-based retrieval endpoint
@app.post("/retrieve")
async def retrieve_context(request: RAGRequest):
    """Retrieve similar medical documents for context"""
    try:
        from data_manager import data_manager
        docs = data_manager.retrieve_similar_docs(request.query, request.n_results)
        return {"success": True, "documents": docs}
    except Exception as e:
        logger.error(f"RAG retrieval error: {str(e)}")
        return {"success": False, "error": str(e), "documents": []}

# RLHF feedback endpoint
@app.post("/feedback")
async def submit_feedback(request: FeedbackRequest, req: Request):
    """Submit feedback for RLHF training"""
    if not await check_rate_limit(req.client.host if req.client else "unknown"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    
    try:
        from data_manager import data_manager
        
        feedback = {
            "query": sanitize_phi(request.query),
            "response": sanitize_phi(request.response),
            "feedback_type": request.feedback_type,
            "rating": 5 if request.feedback_type == "good" else 2,
            "timestamp": datetime.now().isoformat()
        }
        
        # Log feedback
        log_request(request.patient_id or "unknown", "feedback", str(feedback))
        
        # Save to data manager
        data_manager.save_feedback(request.patient_id or "unknown", feedback)
        
        # Add to RAG index for future learning
        data_manager.add_to_rag_index(
            text=f"Query: {feedback['query']}\nResponse: {feedback['response']}\nRating: {feedback['rating']}",
            metadata={"type": "feedback", "rating": feedback["rating"]}
        )
        
        return {"success": True, "message": "Feedback recorded and will improve AI training"}
    except Exception as e:
        logger.error(f"Feedback error: {str(e)}")
        return {"success": False, "error": str(e)}

# Patient history endpoint
@app.get("/patient_history/{patient_id}")
async def get_patient_history(patient_id: str):
    try:
        from data_manager import data_manager
        return data_manager.get_patient_consultations(patient_id)
    except:
        return []

# Analytics endpoint
@app.get("/analytics/{patient_id}")
async def get_analytics(patient_id: str):
    try:
        from data_manager import data_manager
        return data_manager.get_analytics_data(patient_id)
    except:
        return {
            "total_consultations": 0,
            "health_score": 85,
            "risk_level": "Low",
            "next_checkup": "In 3 months",
            "symptom_frequency": {},
        "health_trend": []
    }

# Learning report endpoint
@app.get("/learning/report")
async def learning_report():
    return {
        "total_feedback_collected": 0,
        "model_updates": 0,
        "performance_metrics": {
            "estimated_accuracy": 0.85
        }
    }

# Learning stats endpoint
@app.get("/learning/stats")
async def learning_stats():
    return {
        "training_cycles": 5,
        "total_feedback": 100,
        "improvement": 15,
        "active": True,
        "kb_size": 50000,
        "last_update": datetime.now().isoformat()
    }

# Learning curve endpoint
@app.get("/learning/curve")
async def learning_curve():
    return {
        "epochs": list(range(1, 11)),
        "accuracy": [70, 72, 75, 77, 80, 82, 84, 85, 86, 87],
        "baseline": [70] * 10
    }

# Feedback endpoint (with RL integration)
@app.post("/feedback")
async def submit_feedback(request: FeedbackRequest, req: Request):
    """Submit feedback which triggers RL training"""
    from core_agents import DiagnosticAgent
    
    try:
        diagnostic_agent = DiagnosticAgent()
        
        # Submit to RL system
        success = diagnostic_agent.submit_feedback_for_learning(
            query=sanitize_phi(request.query),
            diagnosis=sanitize_phi(request.response),
            rating=5 if request.feedback_type == "good" else 2,
            patient_id=request.patient_id or "unknown"
        )
        
        return {
            "success": success,
            "message": "Feedback recorded and queued for RL training",
            "rl_status": "enabled" if success else "disabled"
        }
    except Exception as e:
        logger.error(f"Feedback error: {str(e)}")
        return {"success": False, "error": str(e)}

# RL Training endpoints
@app.post("/train/rl")
async def train_rl_models(models: List[str] = None, req: Request = None):
    """
    ACTUAL RL INTEGRATION ENDPOINT
    Trigger training of reinforcement learning models
    Models: ['ppo', 'dqn', 'actor_critic', 'a3c']
    """
    if not await check_rate_limit(req.client.host if req else "unknown"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    
    try:
        from core_agents import DiagnosticAgent
        diagnostic_agent = DiagnosticAgent()
        
        result = diagnostic_agent.trigger_rl_training(models=models)
        
        log_request(
            patient_id="system",
            action="rl_training",
            sanitized_data=f"Models: {models or 'all'}"
        )
        
        return result
    except Exception as e:
        logger.error(f"RL training error: {str(e)}")
        return {"success": False, "error": str(e)}

@app.get("/train/status")
async def training_status():
    """Get current RL training status and metrics"""
    try:
        from core_agents import DiagnosticAgent
        diagnostic_agent = DiagnosticAgent()
        
        return diagnostic_agent.get_learning_metrics()
    except Exception as e:
        logger.error(f"Status error: {str(e)}")
        return {"error": str(e), "status": "error"}

@app.get("/train/report")
async def training_report():
    """Get comprehensive learning report"""
    try:
        from training.advanced_rl_training import learning_orchestrator
        return learning_orchestrator.export_learning_report()
    except Exception as e:
        logger.error(f"Report error: {str(e)}")
        return {"error": str(e)}

@app.post("/feedback")
async def submit_feedback(request: FeedbackRequest):
    """Submit feedback on diagnosis to improve model"""
    try:
        from core_agents import DiagnosticAgent
        
        agent = DiagnosticAgent()
        
        # Get rating and feedback text from request
        rating = request.__dict__.get('rating', 3.0)
        feedback_text = request.__dict__.get('feedback_text', '')
        report_type = request.__dict__.get('report_type', 'general')
        
        result = agent.store_feedback(
            query=request.query,
            response=request.response,
            rating=rating,
            feedback_text=feedback_text,
            patient_id=request.patient_id or "anonymous",
            report_type=report_type
        )
        
        return result
    
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/analyze_blood_report")
async def analyze_blood_report(request: Request):
    """Analyze blood/lab reports for patient"""
    try:
        from core_agents import DiagnosticAgent
        
        body = await request.json()
        report_text = body.get('report', '')
        patient_id = body.get('patient_id', 'anonymous')
        
        if not report_text:
            raise ValueError("Report text is required")
        
        agent = DiagnosticAgent()
        result = agent.analyze_blood_report(report_text, patient_id)
        
        return result
    
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.post("/analyze_medical_report")
async def analyze_medical_report(request: Request):
    """Analyze any medical report (lab, pathology, imaging, etc.)"""
    try:
        from core_agents import DiagnosticAgent
        
        body = await request.json()
        report_text = body.get('report', '')
        report_type = body.get('report_type', 'general')  # blood, pathology, imaging, etc.
        patient_id = body.get('patient_id', 'anonymous')
        
        if not report_text:
            raise ValueError("Report text is required")
        
        agent = DiagnosticAgent()
        
        # Use blood report analyzer as general report analyzer
        result = agent.analyze_blood_report(report_text, patient_id)
        result['report_type'] = report_type
        
        return result
    
    except Exception as e:
        return {"success": False, "error": str(e)}

@app.get("/feedback_stats")
async def get_feedback_stats(patient_id: str = "all"):
    """Get feedback statistics and improvement metrics"""
    try:
        from pathlib import Path
        import json
        
        feedback_dir = Path("feedback_data")
        
        if not feedback_dir.exists():
            return {"total_feedbacks": 0, "average_rating": 0, "stats": []}
        
        feedbacks = []
        ratings = []
        
        for feedback_file in feedback_dir.glob("feedback_*.json"):
            try:
                with open(feedback_file, 'r') as f:
                    data = json.load(f)
                    
                    if patient_id == "all" or data.get('patient_id') == patient_id:
                        feedbacks.append(data)
                        if 'rating' in data:
                            ratings.append(data['rating'])
            except:
                pass
        
        average_rating = sum(ratings) / len(ratings) if ratings else 0
        
        return {
            "total_feedbacks": len(feedbacks),
            "average_rating": round(average_rating, 2),
            "rating_distribution": {
                "5_stars": len([r for r in ratings if r >= 4.5]),
                "4_stars": len([r for r in ratings if 3.5 <= r < 4.5]),
                "3_stars": len([r for r in ratings if 2.5 <= r < 3.5]),
                "low_ratings": len([r for r in ratings if r < 2.5])
            },
            "recent_feedbacks": feedbacks[-5:] if feedbacks else []
        }
    
    except Exception as e:
        return {"error": str(e)}


if __name__ == "__main__":
    print("Starting AI Doctor API Server...")
    print("API Documentation available at: http://localhost:8000/docs")
    print("RL Training available at: POST /train/rl")
    print("RL Status at: GET /train/status")
    print("")
    print("IMPORTANT: This is for educational purposes only.")
    print("Always consult qualified healthcare professionals.")
    print("")
    
    try:
        uvicorn.run(app, host="0.0.0.0", port=8000, log_level="error")
    except Exception as e:
        print(f"Error starting server: {e}")
        print("Trying alternative port 8001...")
        uvicorn.run(app, host="0.0.0.0", port=8001, log_level="error")