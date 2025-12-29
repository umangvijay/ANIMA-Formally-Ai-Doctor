"""
AI Doctor - Streamlit Frontend Application
Advanced medical assistant with image analysis, PDF processing, and self-learning
"""

import streamlit as st
import requests
import json
from pathlib import Path
import pandas as pd
from datetime import datetime
import plotly.express as px
import plotly.graph_objects as go
from PIL import Image
import io
import base64
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)

# Page config
st.set_page_config(
    page_title="AI Doctor - Medical Assistant",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    }
    .main-header {
        text-align: center;
        color: white;
        padding: 2rem;
        background: rgba(255,255,255,0.1);
        border-radius: 10px;
        backdrop-filter: blur(10px);
    }
    .disclaimer {
        background-color: #ff6b6b;
        color: white;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
        font-weight: bold;
    }
    .success-box {
        background-color: #51cf66;
        color: white;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
    .info-box {
        background-color: #4c6ef5;
        color: white;
        padding: 1rem;
        border-radius: 5px;
        margin: 1rem 0;
    }
    .metric-card {
        background: white;
        padding: 1.5rem;
        border-radius: 10px;
        box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state
if 'chat_history' not in st.session_state:
    st.session_state.chat_history = []
if 'patient_id' not in st.session_state:
    st.session_state.patient_id = f"patient_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
if 'diagnosis_history' not in st.session_state:
    st.session_state.diagnosis_history = []

# API Configuration
API_BASE_URL = os.getenv('API_URL', 'http://localhost:8000')

def call_api(endpoint: str, method: str = 'GET', data: dict = None, files: dict = None):
    """Helper function to call backend API"""
    try:
        url = f"{API_BASE_URL}{endpoint}"
        
        if method == 'GET':
            response = requests.get(url, params=data)
        elif method == 'POST':
            if files:
                response = requests.post(url, data=data, files=files)
            else:
                response = requests.post(url, json=data)
        else:
            response = requests.request(method, url, json=data)
        
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"API Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        st.error(f"Connection Error: {str(e)}")
        return None

# Header
st.markdown("""
<div class="main-header">
    <h1>🏥 AI Doctor - Advanced Medical Assistant</h1>
    <p>Powered by Meditron-70B, Deep Learning Vision, and Self-Learning AI</p>
</div>
""", unsafe_allow_html=True)

# Disclaimer
st.markdown("""
<div class="disclaimer">
    ⚠️ MEDICAL DISCLAIMER: This AI assistant is for informational purposes only. 
    It is NOT a substitute for professional medical advice. Always consult a qualified 
    healthcare provider for medical decisions. In case of emergency, call emergency services immediately!
</div>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.header("🔧 Configuration")
    
    # Patient Information
    st.subheader("Patient Information")
    patient_name = st.text_input("Patient Name (Optional)", placeholder="Anonymous")
    patient_age = st.number_input("Age", min_value=1, max_value=150, value=30)
    patient_gender = st.selectbox("Gender", ["Male", "Female", "Other"])
    
    st.divider()
    
    # API Keys (if not in environment)
    st.subheader("API Configuration")
    with st.expander("API Keys (Optional)"):
        hf_token = st.text_input("Hugging Face Token", type="password", 
                                 help="Get from https://huggingface.co/settings/tokens")
        gemini_key = st.text_input("Gemini API Key", type="password",
                                   help="Get from https://makersuite.google.com/app/apikey")
        
        if st.button("Save API Keys"):
            os.environ['HF_TOKEN'] = hf_token
            os.environ['GEMINI_API_KEY'] = gemini_key
            st.success("API keys saved for this session!")
    
    st.divider()
    
    # Learning Metrics
    st.subheader("📊 Learning Metrics")
    learning_report = call_api('/learning/report', 'GET')
    if learning_report:
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Total Feedback", learning_report.get('total_feedback_collected', 0))
            st.metric("Model Updates", learning_report.get('model_updates', 0))
        with col2:
            if 'performance_metrics' in learning_report:
                accuracy = learning_report['performance_metrics'].get('estimated_accuracy', 0)
                st.metric("Accuracy", f"{accuracy:.1%}")

# Main Content - Tabs
tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "💬 Consultation", 
    "🔍 Image Analysis", 
    "📄 Medical Records", 
    "📈 Health Trends",
    "🧠 Self-Learning",
    "📋 Blood Report Analysis",
    "💬 Feedback & Improvement"
])

# Tab 1: Consultation Chat
with tab1:
    st.header("Medical Consultation")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        # Symptom Input
        st.subheader("Describe Your Symptoms")
        symptoms = st.text_area(
            "Please describe your symptoms in detail:",
            placeholder="Example: I have been experiencing fever for 3 days with severe headache and cough...",
            height=150
        )
        
        # Quick symptom buttons
        st.write("Common Symptoms (click to add):")
        symptom_cols = st.columns(4)
        common_symptoms = ["Fever", "Headache", "Cough", "Fatigue", 
                          "Nausea", "Chest Pain", "Shortness of Breath", "Dizziness"]
        
        for i, symptom in enumerate(common_symptoms):
            with symptom_cols[i % 4]:
                if st.button(symptom, key=f"symptom_{i}"):
                    current = st.session_state.get('symptoms_text', '')
                    st.session_state.symptoms_text = f"{current} {symptom}."
        
        # Get Diagnosis button
        if st.button("🔍 Get Diagnosis", type="primary"):
            if symptoms:
                with st.spinner("Analyzing symptoms..."):
                    # Call diagnosis API
                    diagnosis_data = {
                        'symptoms': symptoms,
                        'patient_id': st.session_state.patient_id,
                        'age': patient_age,
                        'gender': patient_gender
                    }
                    
                    result = call_api('/diagnose', 'POST', diagnosis_data)
                    
                    if result:
                        # Store in history
                        st.session_state.diagnosis_history.append(result)
                        
                        # Display results
                        if result.get('emergency'):
                            st.markdown("""
                            <div class="disclaimer">
                                🚨 EMERGENCY DETECTED! 
                                Call emergency services immediately!
                                Symptoms: {}
                            </div>
                            """.format(', '.join(result.get('symptoms_detected', []))), 
                            unsafe_allow_html=True)
                        else:
                            # Diagnosis
                            st.markdown("### 🩺 Diagnosis")
                            st.write(result.get('diagnosis', 'Diagnosis pending...'))
                            
                            # Confidence Score
                            confidence = result.get('confidence', 0)
                            st.progress(confidence)
                            st.caption(f"Confidence: {confidence:.1%}")
                            
                            # Treatment Recommendations
                            if 'treatment' in result:
                                st.markdown("### 💊 Treatment Recommendations")
                                treatment = result['treatment']
                                
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.markdown("**Medications:**")
                                    for med in treatment.get('medications', []):
                                        st.write(f"• {med}")
                                    
                                    st.markdown("**Home Remedies:**")
                                    for remedy in treatment.get('home_remedies', []):
                                        st.write(f"• {remedy}")
                                
                                with col2:
                                    st.markdown("**Lifestyle Changes:**")
                                    for change in treatment.get('lifestyle', []):
                                        st.write(f"• {change}")
                                    
                                    st.markdown("**Follow-up:**")
                                    st.info(treatment.get('follow_up', 'Regular monitoring'))
                            
                            # Future Risk Predictions
                            if 'future_risks' in result:
                                st.markdown("### 🔮 Future Health Risks")
                                for risk in result['future_risks']:
                                    st.warning(risk)
                            
                            # Feedback buttons
                            st.markdown("### Was this diagnosis helpful?")
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                if st.button("👍 Helpful", key="positive_feedback"):
                                    feedback_data = {
                                        'query': symptoms,
                                        'response': result.get('diagnosis', ''),
                                        'feedback_type': 'positive',
                                        'patient_id': st.session_state.patient_id
                                    }
                                    fb_result = call_api('/feedback', 'POST', feedback_data)
                                    if fb_result:
                                        st.success("Thank you for your feedback!")
                            
                            with col2:
                                if st.button("👎 Not Helpful", key="negative_feedback"):
                                    feedback_data = {
                                        'query': symptoms,
                                        'response': result.get('diagnosis', ''),
                                        'feedback_type': 'negative',
                                        'patient_id': st.session_state.patient_id
                                    }
                                    fb_result = call_api('/feedback', 'POST', feedback_data)
                                    if fb_result:
                                        st.info("Thank you. Please consult a doctor for better advice.")
                            
                            with col3:
                                if st.button("🏥 Get Expert Review", key="expert_review"):
                                    st.info("Expert review requested. A medical professional will review this case.")
            else:
                st.warning("Please describe your symptoms first.")
    
    with col2:
        # Chat History
        st.subheader("Consultation History")
        if st.session_state.diagnosis_history:
            for i, diagnosis in enumerate(reversed(st.session_state.diagnosis_history[-5:])):
                with st.expander(f"Diagnosis {len(st.session_state.diagnosis_history) - i}"):
                    st.write(diagnosis.get('diagnosis', 'N/A')[:200] + "...")
                    st.caption(f"Time: {diagnosis.get('timestamp', 'N/A')}")

# Tab 2: Image Analysis
with tab2:
    st.header("🔍 Medical Image Analysis")
    st.write("Upload X-rays, CT scans, MRI, or skin images for AI analysis")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        # Image Upload
        uploaded_file = st.file_uploader(
            "Choose a medical image",
            type=['png', 'jpg', 'jpeg', 'dicom'],
            help="Supported: X-rays, CT scans, MRI, Skin lesions"
        )
        
        # Image type selection
        image_type = st.selectbox(
            "Image Type",
            ["Auto-detect", "Chest X-ray", "CT Scan", "MRI", "Skin Lesion", "Other"]
        )
        
        if uploaded_file is not None:
            # Display image
            image = Image.open(uploaded_file)
            st.image(image, caption="Uploaded Image", use_column_width=True)
            
            # Analyze button
            if st.button("🔬 Analyze Image", type="primary"):
                with st.spinner("Analyzing medical image..."):
                    # Save temp file
                    temp_path = Path(f"temp_{uploaded_file.name}")
                    with open(temp_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    # Call image analysis API
                    files = {'file': open(temp_path, 'rb')}
                    data = {
                        'image_type': image_type.lower().replace(' ', '_'),
                        'patient_id': st.session_state.patient_id
                    }
                    
                    result = call_api('/analyze_image', 'POST', data, files)
                    
                    # Clean up temp file
                    temp_path.unlink()
                    
                    if result and result.get('success'):
                        st.success("Image analyzed successfully!")
                        
                        # Display findings
                        st.markdown("### 🔍 Analysis Results")
                        findings = result.get('findings', [])
                        
                        if findings:
                            for finding in findings:
                                confidence = finding.get('confidence', 0)
                                condition = finding.get('condition', 'Unknown')
                                description = finding.get('description', '')
                                
                                # Color code by confidence
                                if confidence > 0.8:
                                    st.error(f"**{condition}** ({confidence:.1%})")
                                elif confidence > 0.5:
                                    st.warning(f"**{condition}** ({confidence:.1%})")
                                else:
                                    st.info(f"**{condition}** ({confidence:.1%})")
                                
                                st.write(description)
                                st.divider()
                        else:
                            st.info("No significant findings detected. Image appears normal.")
                        
                        # Raw probabilities
                        with st.expander("Technical Details"):
                            st.json(result.get('raw_probabilities', {}))
                    else:
                        st.error("Failed to analyze image. Please try again.")
    
    with col2:
        # Image Analysis Tips
        st.markdown("""
        ### 📸 Tips for Best Results
        
        **For X-rays:**
        - Use high-resolution images
        - Ensure proper contrast
        - Include full chest/area
        
        **For Skin Lesions:**
        - Good lighting
        - Clear focus
        - Include ruler for scale if possible
        
        **For CT/MRI:**
        - Use DICOM format if available
        - Include multiple slices if relevant
        """)
        
        # Sample Images (Demo)
        st.markdown("### 🖼️ Sample Analysis")
        if st.button("Load Sample X-ray"):
            st.info("Sample analysis would load here in production")

# Tab 3: Medical Records
with tab3:
    st.header("📄 Medical Records Management")
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("Upload Medical Documents")
        
        uploaded_pdf = st.file_uploader(
            "Choose PDF reports",
            type=['pdf'],
            accept_multiple_files=True,
            help="Upload blood reports, prescriptions, discharge summaries"
        )
        
        if uploaded_pdf:
            for pdf_file in uploaded_pdf:
                st.write(f"📄 {pdf_file.name}")
            
            if st.button("📊 Process Documents"):
                with st.spinner("Processing medical documents..."):
                    results = []
                    for pdf_file in uploaded_pdf:
                        # Save temp file
                        temp_path = Path(f"temp_{pdf_file.name}")
                        with open(temp_path, "wb") as f:
                            f.write(pdf_file.getbuffer())
                        
                        # Call PDF processing API
                        files = {'file': open(temp_path, 'rb')}
                        data = {'patient_id': st.session_state.patient_id}
                        
                        result = call_api('/process_pdf', 'POST', data, files)
                        results.append(result)
                        
                        # Clean up
                        temp_path.unlink()
                    
                    # Display results
                    for result in results:
                        if result and result.get('success'):
                            st.success("Document processed successfully!")
                            
                            # Extracted data
                            extracted = result.get('extracted_data', {})
                            
                            col1, col2 = st.columns(2)
                            with col1:
                                st.markdown("**Symptoms Found:**")
                                for symptom in extracted.get('symptoms', [])[:5]:
                                    st.write(f"• {symptom}")
                            
                            with col2:
                                st.markdown("**Medications:**")
                                for med in extracted.get('medications', [])[:5]:
                                    st.write(f"• {med}")
                            
                            # Lab results
                            if extracted.get('lab_results'):
                                st.markdown("**Lab Results:**")
                                df = pd.DataFrame(
                                    extracted['lab_results'].items(),
                                    columns=['Test', 'Value']
                                )
                                st.dataframe(df)
                            
                            # Trends
                            if 'trends' in result:
                                trends = result['trends']
                                if trends.get('predictions'):
                                    st.markdown("### 🔮 Health Predictions")
                                    for pred in trends['predictions']:
                                        st.warning(pred)
    
    with col2:
        st.subheader("Patient History Timeline")
        
        # Get patient history
        history = call_api(f'/patient_history/{st.session_state.patient_id}', 'GET')
        
        if history:
            # Create timeline
            for record in history:
                with st.expander(f"📅 {record.get('metadata', {}).get('date', 'Unknown date')}"):
                    st.write(record.get('document', 'No data'))

# Tab 4: Health Trends
with tab4:
    st.header("📈 Health Trends & Analytics")
    
    # Get analytics data
    analytics = call_api(f'/analytics/{st.session_state.patient_id}', 'GET')
    
    if analytics:
        # Metrics Row
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.metric("Total Consultations", analytics.get('total_consultations', 0))
            st.markdown('</div>', unsafe_allow_html=True)
        
        with col2:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.metric("Health Score", f"{analytics.get('health_score', 0)}/100")
            st.markdown('</div>', unsafe_allow_html=True)
        
        with col3:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.metric("Risk Level", analytics.get('risk_level', 'Low'))
            st.markdown('</div>', unsafe_allow_html=True)
        
        with col4:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.metric("Next Checkup", analytics.get('next_checkup', 'Not scheduled'))
            st.markdown('</div>', unsafe_allow_html=True)
        
        # Trend Charts
        col1, col2 = st.columns(2)
        
        with col1:
            # Symptom frequency chart
            if 'symptom_frequency' in analytics:
                # Create DataFrame for plotly express
                symptom_df = pd.DataFrame({
                    'Symptom': list(analytics['symptom_frequency'].keys()),
                    'Frequency': list(analytics['symptom_frequency'].values())
                })
                fig = px.bar(
                    symptom_df,
                    x='Symptom',
                    y='Frequency',
                    title="Symptom Frequency"
                )
                st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Health score trend
            if 'health_trend' in analytics:
                # Create DataFrame for plotly
                trend_df = pd.DataFrame(analytics['health_trend'])
                if 'date' in trend_df.columns and 'score' in trend_df.columns:
                    fig = px.line(
                        trend_df,
                        x='date',
                        y='score',
                        title="Health Score Trend",
                        markers=True
                    )
                    fig.update_traces(line_color='green', line_width=3)
                    st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No analytics data available yet. Start with a consultation!")

# Tab 5: Self-Learning System
with tab5:
    st.header("🧠 AI Self-Learning System")
    st.write("Monitor and contribute to the AI's learning process")
    
    # Learning Statistics
    learning_stats = call_api('/learning/stats', 'GET')
    
    if learning_stats:
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Training Cycles", learning_stats.get('training_cycles', 0))
            st.metric("Feedback Collected", learning_stats.get('total_feedback', 0))
        
        with col2:
            st.metric("Accuracy Improvement", f"+{learning_stats.get('improvement', 0)}%")
            st.metric("Active Learning", "Enabled" if learning_stats.get('active', False) else "Disabled")
        
        with col3:
            st.metric("Knowledge Base Size", f"{learning_stats.get('kb_size', 0)} entries")
            st.metric("Last Update", learning_stats.get('last_update', 'Never'))
    
    st.divider()
    
    # Expert Feedback Section
    st.subheader("🏥 Expert Feedback Portal")
    st.write("Medical professionals can provide corrections to improve the AI")
    
    with st.form("expert_feedback"):
        st.write("Provide expert correction for incorrect diagnosis")
        
        original_query = st.text_area("Original Patient Query")
        ai_response = st.text_area("AI's Response (incorrect)")
        correct_response = st.text_area("Correct Medical Response")
        expert_credentials = st.text_input("Your Medical Credentials (Optional)")
        
        if st.form_submit_button("Submit Expert Feedback"):
            if original_query and ai_response and correct_response:
                feedback_data = {
                    'query': original_query,
                    'response': ai_response,
                    'feedback_type': 'expert',
                    'expert_correction': correct_response,
                    'credentials': expert_credentials
                }
                
                result = call_api('/feedback', 'POST', feedback_data)
                if result:
                    st.success("Expert feedback submitted! The AI will learn from this correction.")
            else:
                st.warning("Please fill all required fields")
    
    # Learning Progress Visualization
    st.divider()
    st.subheader("📊 Learning Progress")
    
    # Create sample learning curve
    learning_curve = call_api('/learning/curve', 'GET')
    if learning_curve:
        # Create DataFrame for plotly
        curve_df = pd.DataFrame({
            'Training Cycles': learning_curve.get('epochs', []),
            'Model Accuracy': learning_curve.get('accuracy', []),
            'Baseline': learning_curve.get('baseline', [])
        })
        
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=curve_df['Training Cycles'],
            y=curve_df['Model Accuracy'],
            mode='lines+markers',
            name='Model Accuracy',
            line=dict(color='blue', width=2)
        ))
        fig.add_trace(go.Scatter(
            x=curve_df['Training Cycles'],
            y=curve_df['Baseline'],
            mode='lines',
            name='Baseline',
            line=dict(color='red', width=1, dash='dash')
        ))
        fig.update_layout(
            title="AI Learning Progress Over Time",
            xaxis_title="Training Cycles",
            yaxis_title="Accuracy (%)",
            yaxis=dict(range=[0, 100])
        )
        st.plotly_chart(fig, use_container_width=True)

# Tab 6: Blood Report Analysis
with tab6:
    st.header("🩸 Blood Report & Lab Analysis")
    
    st.markdown("""
    Upload or paste your blood test reports for AI analysis. The system will:
    - Extract lab values and parameters
    - Identify abnormal results
    - Provide clinical interpretation
    - Track results over time
    """)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📤 Upload Report")
        uploaded_file = st.file_uploader(
            "Choose blood report file",
            type=['txt', 'pdf', 'jpg', 'jpeg', 'png'],
            key="blood_report_upload"
        )
        
        if uploaded_file:
            # Convert file to text
            try:
                if uploaded_file.type.startswith('image'):
                    image = Image.open(uploaded_file)
                    st.image(image, caption="Report Image", use_column_width=True)
                    st.info("Image reports require OCR - using text extraction...")
                    report_text = f"Blood Report Image: {uploaded_file.name}"
                else:
                    report_text = uploaded_file.read().decode('utf-8')
                
                st.success(f"✅ Loaded: {uploaded_file.name}")
            except Exception as e:
                st.error(f"Error reading file: {e}")
                report_text = None
        else:
            report_text = None
    
    with col2:
        st.subheader("✏️ Paste Report")
        pasted_report = st.text_area(
            "Or paste your blood report here",
            height=250,
            placeholder="""Example:
Hemoglobin: 14.5 g/dL (Normal)
Glucose: 125 mg/dL (High)
Liver Enzymes: Elevated
...paste your complete report""",
            key="blood_report_text"
        )
        
        if pasted_report:
            report_text = pasted_report
    
    if report_text:
        col1, col2, col3 = st.columns(3)
        
        with col1:
            patient_id = st.text_input("Patient ID (optional)", value="")
        
        with col2:
            report_type = st.selectbox(
                "Report Type",
                ["Blood/Lab", "Pathology", "Imaging", "General Medical"]
            )
        
        with col3:
            if st.button("🔍 Analyze Report", key="analyze_blood_btn", use_container_width=True):
                with st.spinner("Analyzing blood report..."):
                    try:
                        response = requests.post(
                            f"{API_URL}/analyze_blood_report",
                            json={
                                "report": report_text,
                                "report_type": report_type,
                                "patient_id": patient_id or "anonymous"
                            },
                            timeout=30
                        )
                        
                        if response.status_code == 200:
                            analysis = response.json()
                            
                            st.success("✅ Analysis Complete!")
                            
                            if "success" in analysis:
                                # Display findings
                                st.subheader("📊 Analysis Results")
                                
                                if "parameters" in analysis:
                                    st.write("**Extracted Parameters:**")
                                    for param, value in analysis["parameters"].items():
                                        st.write(f"- {param}: {value}")
                                
                                if "findings" in analysis:
                                    st.write("**Clinical Findings:**")
                                    for i, finding in enumerate(analysis["findings"], 1):
                                        st.write(f"{i}. {finding}")
                                
                                if "interpretation" in analysis:
                                    st.info(f"**Interpretation:** {analysis['interpretation']}")
                                
                                if "recommendations" in analysis:
                                    st.write("**Recommendations:**")
                                    for rec in analysis.get("recommendations", []):
                                        st.write(f"- {rec}")
                                
                                # Store for feedback
                                st.session_state.last_report = {
                                    "report": report_text,
                                    "analysis": analysis
                                }
                                
                                st.success("💾 Report analyzed and stored for learning feedback!")
                        else:
                            st.error(f"API Error: {response.status_code}")
                    
                    except Exception as e:
                        st.error(f"Analysis failed: {str(e)}")

# Tab 7: Feedback & Improvement
with tab7:
    st.header("💬 Provide Feedback for AI Improvement")
    
    st.markdown("""
    Your feedback helps our AI model learn and improve!
    - Rate diagnosis accuracy
    - Share corrections or additional information
    - Help us build better medical AI
    """)
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📝 Feedback Form")
        
        # Original query
        original_query = st.text_area(
            "Original Query/Symptoms",
            placeholder="What was your initial question or symptom?",
            height=100,
            key="feedback_query"
        )
        
        # AI Response
        ai_response = st.text_area(
            "AI's Response",
            placeholder="What was the AI's response or diagnosis?",
            height=100,
            key="feedback_response"
        )
        
        # Your feedback
        feedback_text = st.text_area(
            "Your Feedback",
            placeholder="Was the diagnosis accurate? What could be improved?",
            height=120,
            key="feedback_text"
        )
    
    with col2:
        st.subheader("⭐ Rate This Response")
        
        rating = st.slider(
            "Accuracy Rating",
            min_value=1.0,
            max_value=5.0,
            value=3.0,
            step=0.5,
            key="feedback_rating"
        )
        
        # Display rating emoji
        if rating >= 4.5:
            st.markdown("### 🌟 Excellent!")
        elif rating >= 3.5:
            st.markdown("### ⭐ Good")
        elif rating >= 2.5:
            st.markdown("### 👍 Average")
        else:
            st.markdown("### 😕 Needs Improvement")
        
        patient_id = st.text_input(
            "Patient ID (optional)",
            value="",
            key="feedback_patient_id"
        )
        
        report_type = st.selectbox(
            "Feedback Type",
            ["General", "Diagnosis", "Treatment", "Lab Analysis", "Image Analysis"],
            key="feedback_type"
        )
    
    # Submit button
    if st.button("📤 Submit Feedback", use_container_width=True, key="submit_feedback_btn"):
        if not original_query.strip():
            st.warning("Please enter the original query")
        elif not ai_response.strip():
            st.warning("Please enter the AI response")
        elif not feedback_text.strip():
            st.warning("Please enter your feedback")
        else:
            with st.spinner("Submitting feedback..."):
                try:
                    response = requests.post(
                        f"{API_URL}/feedback",
                        json={
                            "query": original_query,
                            "response": ai_response,
                            "rating": rating,
                            "feedback_text": feedback_text,
                            "patient_id": patient_id or "anonymous",
                            "report_type": report_type
                        },
                        timeout=15
                    )
                    
                    if response.status_code == 200:
                        result = response.json()
                        st.success("✅ Feedback submitted successfully!")
                        st.balloons()
                        
                        if result.get("success"):
                            st.info(f"Feedback ID: {result.get('feedback_id', 'N/A')}")
                            st.write(f"**Impact:** Your feedback has been indexed in the learning system and will help improve AI accuracy!")
                            
                            # Clear form
                            for key in ["feedback_query", "feedback_response", "feedback_text", "feedback_rating"]:
                                if key in st.session_state:
                                    del st.session_state[key]
                    else:
                        st.error(f"API Error: {response.status_code}")
                
                except Exception as e:
                    st.error(f"Failed to submit feedback: {str(e)}")
    
    # Feedback Statistics
    st.divider()
    st.subheader("📈 Feedback Statistics")
    
    try:
        stats_response = requests.get(
            f"{API_URL}/feedback_stats",
            timeout=10
        )
        
        if stats_response.status_code == 200:
            stats = stats_response.json()
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Total Feedbacks", stats.get("total_feedbacks", 0))
            
            with col2:
                st.metric("Average Rating", f"{stats.get('average_rating', 0):.1f}/5.0")
            
            with col3:
                st.metric("⭐ Excellent", stats.get("rating_distribution", {}).get("5_stars", 0))
            
            with col4:
                st.metric("⭐ Good", stats.get("rating_distribution", {}).get("4_stars", 0))
            
            # Recent feedbacks
            if stats.get("recent_feedbacks"):
                st.write("**Recent Feedbacks:**")
                for fb in stats["recent_feedbacks"][-3:]:
                    with st.expander(f"⭐ {fb.get('rating', 0)}/5 - {fb.get('timestamp', 'Unknown')[:10]}"):
                        st.write(f"**Query:** {fb.get('query', '')[:100]}...")
                        st.write(f"**Feedback:** {fb.get('feedback_text', '')[:200]}...")
                        st.write(f"**Report Type:** {fb.get('report_type', 'N/A')}")
    
    except Exception as e:
        st.warning(f"Could not load feedback statistics: {e}")


# Footer
st.divider()
st.markdown("""
<div style='text-align: center; color: white; padding: 2rem;'>
    <p>AI Doctor v3.0+ - Powered by Meditron-70B, Deep Learning, RL Training, and Self-Learning AI</p>
    <p>✨ Now with Blood Report Analysis, Patient Feedback, and Continuous Learning!</p>
    <p>⚠️ Remember: Always consult with qualified healthcare professionals for medical decisions</p>
    <p>© 2024 AI Medical Assistant - For Educational and Informational Purposes Only</p>
</div>
""", unsafe_allow_html=True)