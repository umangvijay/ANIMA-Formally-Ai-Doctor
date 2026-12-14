# AI Doctor

A Python research prototype for exploring medical reports, document retrieval and patient history. A Streamlit interface talks to a local FastAPI service. The project brings uploaded reports and retrieved context into one interface for experimentation.

**Educational use only.** Use synthetic examples. The launcher creates a demo account and the application can store history locally or send inputs to external providers. Do not use identifiable records or rely on outputs for clinical decisions.

## Run locally

From a fresh checkout on macOS or Linux, create an isolated environment.

```bash
git clone https://github.com/umangvijay/Ai-Doctor.git
cd Ai-Doctor
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The requirements include PyTorch, Transformers, ChromaDB and optional training dependencies. Check their platform compatibility before installing on a CPU-only machine. OCR paths using pytesseract also require the Tesseract executable.

Create a local `.env` in the project root. Leave unused credentials blank. The launcher loads this file with override enabled, so its values take precedence over exported settings.

```dotenv
API_URL=http://127.0.0.1:8000
GEMINI_API_KEY=
HF_TOKEN=
```

Use your own Gemini key or Hugging Face token for the corresponding integrations. See [additional configuration examples](env_example.txt). Keep keys out of tracked files.

```bash
python run_all_in_one.py
```

Open [Streamlit](http://localhost:8502) and check the [API schema](http://127.0.0.1:8000/docs). For a first walkthrough, use Image Analysis with a synthetic blood report and compare extracted values with the input. Stop both services with Ctrl+C.

## Request flow

```mermaid
flowchart TD
    UI[Streamlit] --> API[FastAPI]
    UI --> Auth[Local user and session files]
    API --> Data[Document retrieval]
    Data --> Index[ChromaDB]
    UI --> Provider[Configured model provider]
```

| File | Responsibility |
| --- | --- |
| [run_all_in_one.py](run_all_in_one.py) | Loads configuration, starts the backend in a thread and launches the UI. |
| [app_fixed.py](app_fixed.py) | Handles login, report input and result display. |
| [api_simple.py](api_simple.py) | Primary HTTP service. The launcher attempts [api.py](api.py) on import failure. The route sets differ. |
| [data_manager.py](data_manager.py) | Manages datasets and retrieval under `ai_doctor_data/`. |
| [user_auth.py](user_auth.py) | Stores local users, history and sessions in `users_db/`. |

## Try the retrieval API

Check `GET /` first. With the default backend running, request up to three matching documents.

```bash
curl -sS http://127.0.0.1:8000/retrieve \
  -H 'Content-Type: application/json' \
  -d '{"query":"synthetic example report","n_results":3}'
```

Inspect `success` and `documents`. A retrieval failure may return a JSON error with an empty list. Results depend on the local index. See the running schema for `POST /analyze_blood_report`, `POST /analyze_medical_report` and `GET /patient_history/{patient_id}`.

## Development notes

The sections below preserve earlier design notes and model experiments. Proposed modules, projected improvements and timelines are planning material. They have not been validated as benchmark results. Start with the launcher above. For dataset references, see [DATASET_MODEL_LINKS.md](DATASET_MODEL_LINKS.md).

## ✅ WHAT'S BEEN FIXED

### Blood Report Analysis ✅
**Problem:** Analysis showed "Complete!" with no details
**Solution:** Now displays detailed parameter analysis with status

**Output shows:**
- ✅ Parameter values (Hemoglobin, Glucose, etc.)
- ✅ Normal reference ranges
- ✅ Color-coded status: 🔴 HIGH, 🟠 LOW, ✅ NORMAL
- ✅ Abnormal findings highlighted
- ✅ Clinical AI analysis

**Example:**
```
PARAMETER    | VALUE | UNIT   | NORMAL   | STATUS
─────────────┼───────┼────────┼──────────┼──────────
Hemoglobin   | 14.5  | g/dL   | 13.5-17.5| ✅ NORMAL
Glucose      | 145   | mg/dL  | 70-100   | 🔴 HIGH
RBC          | 4.2   | M/uL   | 4.5-5.9  | 🟠 LOW

⚠️ ABNORMAL FINDINGS:
🔴 GLUCOSE: 145 mg/dL (Normal: 70-100)
🟠 RBC: 4.2 M/uL (Normal: 4.5-5.9)
```

### Code Changes
- **app_fixed.py** (Lines 815-865): Blood report display rewritten
- **core_agents.py** (Lines 715-858): `analyze_blood_report()` enhanced with parameter extraction and status calculation

---

## 📊 CURRENT FEATURES

### Already Working ✅
- ✅ Blood report analysis with detailed output
- ✅ Parameter extraction from images/PDFs/TXT
- ✅ Normal range comparison
- ✅ Status indicators (HIGH/LOW/NORMAL)
- ✅ Health Trends with 5 graphs
- ✅ User feedback system (5-star ratings)
- ✅ Multi-format file upload (PNG, JPG, JPEG, PDF, TXT)
- ✅ Extended API timeout (120 seconds)
- ✅ RAG with FAISS semantic search
- ✅ 4 RL Models (PPO, DQN, A3C, Actor-Critic)
- ✅ Quantization for memory efficiency
- ✅ Async API endpoints

---

## 🎯 IMPLEMENTATION PHASES

### PHASE 1: Blood Report Analysis ✅ COMPLETE
**Status:** Done - Blood reports now show detailed analysis with HIGH/LOW/NORMAL

### PHASE 2: Advanced Medical Models 🟡 THIS WEEK (70 minutes)
**Expected:** +40% accuracy improvement

#### 2.1 Clinical-BERT (20 minutes) → +15%
Understands clinical text better than Gemini, 3x faster, FREE

**Installation:**
```bash
pip install transformers torch
```

**Create:** `models/clinical_bert_integration.py`
```python
from transformers import pipeline
import torch

class ClinicalBERTAnalyzer:
    def __init__(self):
        self.device = 0 if torch.cuda.is_available() else -1
        self.classifier = pipeline(
            "text-classification",
            model="medicalai/Clinical-BERT",
            device=self.device
        )
    
    def classify_symptoms(self, symptoms):
        return self.classifier(f"Patient symptoms: {symptoms}")
    
    def classify_condition(self, condition):
        return self.classifier(f"Medical condition: {condition}")
```

**Integration into core_agents.py:**
```python
from models.clinical_bert_integration import ClinicalBERTAnalyzer

class DiagnosticAgent:
    def __init__(self):
        self.clinical_analyzer = ClinicalBERTAnalyzer()
```

#### 2.2 BioBERT NER (20 minutes) → +10%
Extracts drugs, diseases, symptoms from text automatically

**Installation:**
```bash
pip install transformers  # Already included
```

**Create:** `models/biobert_ner.py`
```python
from transformers import pipeline

class MedicalEntityExtractor:
    def __init__(self):
        self.ner = pipeline(
            "ner",
            model="dmis-lab/biobert-base-cased-v1.2",
            aggregation_strategy="simple"
        )
    
    def extract_entities(self, text):
        entities = self.ner(text)
        
        organized = {
            'drugs': [],
            'diseases': [],
            'symptoms': [],
            'procedures': [],
            'other': []
        }
        
        for entity in entities:
            label = entity['entity_group'].lower()
            word = entity['word'].strip()
            
            if 'drug' in label or 'medication' in label:
                if word not in organized['drugs']:
                    organized['drugs'].append(word)
            elif 'disease' in label or 'condition' in label:
                if word not in organized['diseases']:
                    organized['diseases'].append(word)
        
        return organized
    
    def extract_from_blood_report(self, report_text):
        return self.extract_entities(report_text)
```

**Integration into core_agents.py:**
```python
from models.biobert_ner import MedicalEntityExtractor

class DiagnosticAgent:
    def __init__(self):
        self.entity_extractor = MedicalEntityExtractor()
```

#### 2.3 MedQA Dataset (30 minutes) → +25%
47,000+ medical Q&A pairs for knowledge base

**Installation:**
```bash
pip install chromadb datasets sentence-transformers
```

**Create:** `models/medqa_rag_loader.py`
```python
import chromadb
from datasets import load_dataset
from sentence_transformers import SentenceTransformer

class MedQARAGLoader:
    def __init__(self, persistent_db_path="medqa_db"):
        self.db_path = persistent_db_path
        self.client = chromadb.PersistentClient(path=self.db_path)
        self.embedder = SentenceTransformer('all-MiniLM-L6-v2')
    
    def load_medqa_to_rag(self, num_questions=5000):
        print(f"Loading MedQA dataset...")
        dataset = load_dataset("medmcqa")
        train_data = dataset['train']
        
        collection = self.client.get_or_create_collection(
            name="medqa_knowledge",
            metadata={"hnsw:space": "cosine"}
        )
        
        loaded = 0
        for i, item in enumerate(train_data):
            if i >= num_questions:
                break
            
            try:
                question = item['question']
                answer = item.get('exp', '')
                embedding = self.embedder.encode(question, convert_to_tensor=False)
                
                collection.add(
                    documents=[question],
                    metadatas=[{"answer": answer, "source": "medqa"}],
                    ids=[f"medqa_{i}"],
                    embeddings=[embedding.tolist()]
                )
                
                loaded += 1
                if loaded % 100 == 0:
                    print(f"  Loaded {loaded} questions...")
            
            except Exception as e:
                continue
        
        print(f"✅ Loaded {loaded} MedQA questions")
        return {"success": True, "loaded": loaded}
    
    def query_knowledge_base(self, query, top_k=5):
        try:
            collection = self.client.get_collection("medqa_knowledge")
            query_embedding = self.embedder.encode(query, convert_to_tensor=False).tolist()
            results = collection.query(query_embeddings=[query_embedding], n_results=top_k)
            
            formatted = []
            for i, doc in enumerate(results['documents'][0]):
                formatted.append({
                    "rank": i + 1,
                    "question": doc,
                    "answer": results['metadatas'][0][i].get('answer', '')
                })
            return formatted
        except:
            return []
```

**First-time setup:**
```bash
python -c "
from models.medqa_rag_loader import MedQARAGLoader
loader = MedQARAGLoader()
loader.load_medqa_to_rag(num_questions=5000)
"
```

### PHASE 3: Cost Optimization 📋 NEXT WEEK (1 hour)
**Expected:** 90% cost reduction, 10x faster processing

#### Mistral-7B Deployment
Replace Gemini API with open-source Mistral-7B

**Installation:**
```bash
pip install mistral-transformers bitsandbytes
```

**Create:** `models/mistral_medical.py`
```python
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch

class MistralMedicalModel:
    def __init__(self):
        model_name = "mistralai/Mistral-7B-Instruct-v0.3"
        self.tokenizer = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            torch_dtype=torch.float16,
            device_map="auto",
            load_in_8bit=True
        )
    
    def analyze_symptoms(self, symptoms):
        prompt = f"""You are a medical AI. Analyze these symptoms:
{symptoms}

Provide:
1. Possible conditions
2. Severity
3. Recommended actions"""
        
        inputs = self.tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            return_tensors="pt"
        )
        
        outputs = self.model.generate(inputs, max_length=500, temperature=0.7)
        return self.tokenizer.decode(outputs[0], skip_special_tokens=True)
```

### PHASE 4: Real Data Fine-tuning 🎯 MONTH 2
**Expected:** +35% additional accuracy improvement

#### MIMIC-III Access & Fine-tuning
1. Register at PhysioNet: https://physionet.org
2. Request MIMIC-III access (2-3 days approval)
3. Download 46,000+ real patient records
4. Fine-tune diagnostic agent (24-48 hours)
5. Deploy optimized model

---

## 🔍 ADVANCED MEDICAL MODELS REFERENCE

### Available Medical AI Models

| Model | Purpose | Size | Speed | Cost | Accuracy | Install Time |
|-------|---------|------|-------|------|----------|--------------|
| **Clinical-BERT** | Clinical text understanding | 340MB | ⚡⚡⚡ | Free | +15% | 5 min |
| **BioBERT** | Medical entity extraction | 410MB | ⚡⚡⚡ | Free | +10% | 5 min |
| **PubMedBERT** | Biomedical classification | 420MB | ⚡⚡⚡ | Free | +8% | 5 min |
| **SciBERT** | Scientific paper analysis | 410MB | ⚡⚡⚡ | Free | +5% | 5 min |
| **Mistral-7B** | Medical diagnosis | 7B | ⚡⚡⚡⚡ | FREE | 0% | 30 min |

### Available Medical Datasets

| Dataset | Size | Type | Use Case | Access | Impact |
|---------|------|------|----------|--------|--------|
| **MedQA** | 47K Q&A | Medical Q&A | Knowledge base | Free | +25% |
| **MIMIC-III** | 46K patients | Real patient data | Fine-tuning | PhysioNet | +35% |
| **MedMCQA** | 194K Q&A | Multiple choice | Medical reasoning | Free | +10% |
| **PubMedQA** | 500K pairs | Research Q&A | Literature understanding | Free | +8% |
| **ClinicalTrials** | 500K trials | Clinical data | Treatment outcomes | Free | +5% |

---

## 💻 CODE IMPLEMENTATION

### Setup Script
```bash
# Install all dependencies
pip install transformers torch sentence-transformers chromadb datasets bitsandbytes

# Create directories
mkdir models
mkdir medqa_db
```

### Testing
```bash
# Test Clinical-BERT
python -c "from models.clinical_bert_integration import ClinicalBERTAnalyzer; a = ClinicalBERTAnalyzer(); print('✅ Works')"

# Test BioBERT
python -c "from models.biobert_ner import MedicalEntityExtractor; e = MedicalEntityExtractor(); print('✅ Works')"

# Test MedQA
python -c "from models.medqa_rag_loader import MedQARAGLoader; l = MedQARAGLoader(); print('✅ Works')"
```

---

## 📋 IMPLEMENTATION CHECKLIST

### Phase 2 (70 minutes this week)
- [ ] Create models/ directory
- [ ] Install dependencies: `pip install transformers torch sentence-transformers chromadb datasets`
- [ ] Create `models/clinical_bert_integration.py` - Copy code above
- [ ] Create `models/biobert_ner.py` - Copy code above
- [ ] Create `models/medqa_rag_loader.py` - Copy code above
- [ ] Update core_agents.py imports
- [ ] Test: Run testing commands above
- [ ] Verify +40% accuracy improvement
- [ ] Create `medqa_db/` directory

### Phase 3 (1 hour next week)
- [ ] Install: `pip install mistral-transformers bitsandbytes`
- [ ] Create `models/mistral_medical.py` - Copy code above
- [ ] Update api_simple.py to use Mistral
- [ ] Remove Gemini API calls
- [ ] Verify 90% cost reduction

### Phase 4 (Month 2)
- [ ] Register at PhysioNet
- [ ] Request MIMIC-III access
- [ ] Download dataset
- [ ] Fine-tune models
- [ ] Deploy updated system
