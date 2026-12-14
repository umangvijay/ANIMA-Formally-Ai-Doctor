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

Use [`.env.example`](.env.example) as a template for a local `.env` in the project root. Leave unused credentials blank. The launcher loads this file with override enabled, so its values take precedence over exported settings.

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

## Tests and limitations

The [account persistence tests](tests/test_local_accounts.py) use temporary directories and do not require provider keys.

```bash
python -m unittest discover -s tests -p 'test_local_accounts.py' -v
```

[GitHub Actions](https://github.com/umangvijay/Ai-Doctor/actions/workflows/unit-tests.yml) runs these checks for duplicate account handling and session invalidation. They do not measure extraction accuracy or clinical performance.

For a report walkthrough, compare each extracted parameter, unit, reference interval and status against a synthetic source document. Check for missed rows and incorrect units before interpreting any trend. The interface can flag values as high, low or normal. OCR and model outputs can contain errors.

## Development roadmap

- Add synthetic report fixtures and regression tests for extraction errors and missing values.
- Evaluate retrieval against a documented set of questions before comparing embedding models.
- Measure latency and memory on the same hardware when testing quantization or new models.

See [dataset and model references](DATASET_MODEL_LINKS.md). The [earlier experiment notes](https://github.com/umangvijay/Ai-Doctor/blob/8ed59f975c52c1a58411b741fe8c8955d3dd7a5b/README.md#development-notes) preserve the proposed integrations and sample code. Their performance projections are unverified.
