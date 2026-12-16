# ANIMA · Auscula

Auscula is the health information prototype in the ANIMA repository. Its React interface connects to a FastAPI service for report processing, retrieval and chat. The application is for educational exploration using synthetic data. It does not provide a diagnosis or replace professional care.

[Try the synthetic report](https://umangvijay.github.io/ml-Projects/showcase/ai-doctor/) · [Architecture](#architecture) · [Local setup](#quickstart) · [Medical disclaimer](#medical-disclaimer)

## Start with a sample report

The browser preview compares four invented markers with example ranges. Look at markers B and C to see how the interface distinguishes a value above a range from one below it. The preview accepts no files and runs independently of the application backend.

For the full experience, start the API and web client in separate terminals. The [chat flow](#how-a-chat-question-flows) explains how the backend retrieves context and returns a response.

Built by **Umang Vijay** · [LinkedIn](https://www.linkedin.com/in/umangvijay/) · [GitHub](https://github.com/umangvijay)

### Theme packs (3D)

The public site ships with two complete, switchable identities (dock, bottom-left), each with distinct
day and night palettes. Every scene is live WebGL (React Three Fiber, lazy-loaded, fully procedural —
no model downloads) and honors drag-to-rotate.

| Pack | Night | Day | Scene |
|---|---|---|---|
| **Deep Scan** (default) | radiology PACS console — bone wireframes on black | a printed film on a light-box — ink slices on bone paper | the body as data: a 42-slice scan volume, a sweeping gantry ring with a live slice counter, a suspended specimen with organ markers, and one amber region-of-interest (click it to focus; control sweep speed 0.5×/1×/2×) |
| **Vitalis Garden** | night pond — bioluminescent cells drifting around a breathing "Ojas" body | morning pond — deeper greens on mint paper | 220 living cells, soft spores, organic calm |

**What Deep Scan represents:** the product's own philosophy rendered — the body treated as data and
sliced into verifiable layers (the deterministic extractor), a scan ring that never stops (the
self-healing/evolving loops), a particle cloud that is the 8,000+-chunk knowledge index, and a single
amber flag: the abnormal value surfaced for review. Monochrome by design — only signals get color.

Graceful degradation: WebGL missing or `prefers-reduced-motion` → the original 2D vital sky map; scenes are
code-split so three.js (~267 KB gzip) only loads when a scene can actually run.

---

## Implementation and deployment considerations

The table summarizes the project’s intended controls. Review the actual configuration and deployment requirements before using the application outside a local demonstration.

| Concern | What Auscula does |
|---|---|
| Auth | JWT access tokens (30 min) + single-use rotating refresh tokens (7 d, hashed at rest), bcrypt (12 rounds), email verification + password reset |
| Encryption at rest | AES-256-GCM field-level encryption for report text, chat content, contact emails (`MASTER_ENCRYPTION_KEY`) |
| Abuse control | Sliding-window rate limiting on all mutating calls (Redis backend available via `REDIS_URL` for multi-instance), strict CORS allow-list, upload validation, optional ClamAV scanning |
| Observability | Structured logs with PHI redaction and request IDs, health endpoints, audit log, optional Sentry (`SENTRY_DSN`) |
| Resilience | Zero hard failures: three AI tiers, per-provider circuit breakers, key pools with auto-rotation, self-healing monitor thread |
| Ops | Health checks, Alembic migrations, Docker images, background loops with a single-instance flag, DB backup CLI |
| Safety | Input guardrails (refusal + injection defense), output guardrails (redaction), fixed crisis protocol for emergencies |

### Additional deployment requirements

- **SSO / SAML / OIDC** and org-level identity management (Auscula has per-user accounts only)
- **Multi-region HA** with replicated Postgres, managed Redis and failover (the code is SQLAlchemy-portable via `DB_URL`, but a HA topology is yours to build)
- **Compliance certification** — SOC 2, HIPAA. Auscula is *HIPAA-ready in spirit* (encryption at rest, audit logs, PHI-redacted logs, deletion rights) but is **not HIPAA-certified out of the box**; certification requires a BAA, signed policies, and audited infrastructure
- **SLAs, on-call, support contracts, procurement paperwork**

And the most important honesty: Auscula is a **medical information system, not a medical device**. It holds
no diagnostic regulatory clearance (no FDA/CE marking), never prescribes, and routes anything that smells
like an emergency to a fixed crisis protocol instead of the AI.

## Architecture

Three tiers, clearly labeled. Tier 1 is the primary path; each tier below removes one cloud dependency but
keeps the answer grounded. The learning loops run as a side system that watches the main one.

```mermaid
flowchart LR
    subgraph Client
        FE["React 19 + Vite + TS\npublic site · app · SSE chat\nglass UI · dark/light themes"]
    end
    subgraph API["FastAPI backend"]
        GW["REST + SSE · JWT auth\nrate limiting · CORS\nsecurity headers · request IDs"]
        GR["Guardrails\ninput: refusal + injection defense\noutput: redaction + citation checks"]
        ENGINES["Medical engines\nsymptom · report · vision"]
        ROUTER["TierRouter\ncircuit breakers"]
        BANDIT["LinUCB + Thompson bandit"]
        RAG["RAG pipeline\nchunk → embed → retrieve (MMR)"]
        STORE[("ChromaDB\n+ SQLite mirror")]
        DB[("SQLite / any SQLAlchemy DB\nusers · reports · chats\nfeedback · audit")]
        LIVE["Live evidence\nWHO · CDC · PubMed · OpenFDA"]
    end
    subgraph LEARN["Learning loops (side system)"]
        RL["Bandit rewards + DPO export"]
        EV["Self-evolve (every 2 h)\nWHO/CDC/PubMed/FDA → novelty detection"]
        HEAL["Self-heal (every 60 s)\nindex · DB · disk · providers"]
    end

    TIER1["TIER 1 — Gemini API + Vertex AI"]:::tier1
    TIER2["TIER 2 — HuggingFace"]:::tier2
    TIER3["TIER 3 — Local models"]:::tier3

    FE -->|HTTPS JSON / SSE| GW --> GR --> ENGINES
    ENGINES --> RAG --> STORE
    ENGINES --> ROUTER
    ROUTER --> BANDIT
    ROUTER --> TIER1
    TIER1 -->|Gemini down / no quota| TIER2
    TIER2 -->|HF down / no keys| TIER3
    ENGINES --> LIVE
    GW --> DB
    LIVE -->|novel topics| RAG
    RL <--> BANDIT
    EV <--> STORE
    HEAL <--> STORE
    HEAL <--> DB
    classDef tier1 fill:#14584a,color:#f6f1e7
    classDef tier2 fill:#3f7d6c,color:#f6f1e7
    classDef tier3 fill:#8a968f,color:#22302b
```

## How a chat question flows

```mermaid
sequenceDiagram
    autonumber
    participant U as User (React)
    participant API as FastAPI
    participant G as Safety + Guardrails
    participant R as TierRouter + Bandit
    participant K as RAG (ChromaDB + mirror)
    participant E as Live evidence (OpenFDA · WHO · CDC · PubMed)
    participant L as Provider (T1 Gemini/Vertex → T2 HF → T3 local)
    participant DB as SQLite (AES-256-GCM fields)

    U->>API: POST /api/chat/stream (JWT)
    API->>G: emergency check → guard_input
    alt emergency / crisis phrases
        G-->>U: fixed crisis protocol (no AI involved)
    else dangerous intent / injection
        G-->>U: kind refusal, message defused (no AI)
    else normal question
        G->>R: defused message + profile
        R->>K: retrieve top-k (MMR) — index + user's own reports
        K-->>R: evidence blocks
        R->>E: FDA labels · WHO/CDC matches · PubMed
        E-->>R: cited live evidence
        R->>L: generate against strict JSON schema
        L-->>R: answer (failed provider? fall through to next)
        R->>G: guard_output — redact doses/harm, strip fake citations
        G->>DB: persist encrypted + bandit reward
        API-->>U: SSE — status → text deltas → final (sections, triage, citations)
    end
```

## The features, in plain language

**Symptom chat.** Type what you feel in normal words — "tired and dizzy when I stand up." You get the likely
causes (each with its proper medical name, everyday name and a definition), symptoms to watch, home care that
is genuinely safe (herbal remedies include botanical names), prevention, and explicit "see a doctor when…"
triggers graded routine / soon / urgent / emergency. Every answer is generated live from retrieved knowledge,
your history and live evidence — nothing is hardcoded.

**Any-report analysis.** Upload blood panels, X-ray/CT/MRI reports, pathology, discharge summaries or
prescriptions — as PDF, DOCX, CSV, TXT or a photo. A deterministic extractor (35+ parameter patterns:
hemoglobin, HbA1c, lipids, thyroid, liver, kidney, vitamins…) pulls verifiable numbers honoring the reference
ranges printed on your own report; the AI explains what's abnormal, joins it into **trends against your
previous uploads**, and suggests questions for your doctor. Reports are indexed so future chats can reference
them.

**The three-tier engine.** Tier 1 = Gemini (API or Vertex AI) with HuggingFace, OpenFDA and local fallbacks.
If Gemini is missing, erroring or out of quota, Tier 2 = HuggingFace + OpenFDA + local. With no cloud keys at
all, Tier 3 = OpenFDA + a local structured composer that answers from the indexed knowledge — shorter and
clearly labeled, never fabricated. Per-provider circuit breakers and key pools (many keys per provider, auto-
rotated, quota-hit keys benched for an hour) mean users never see a provider error.

**ReAct agent.** On cloud tiers the model plans tool calls step by step — retrieve knowledge, patient history,
OpenFDA drug labels, WHO/CDC evidence, PubMed — and synthesizes only after gathering evidence (max 4 steps,
trace shown in the response meta). On Tier 3 the loop is pre-executed and the local composer answers from the
same evidence.

**Guardrails.** Two screens around every LLM call. *Before:* dangerous-intent requests (overdose how-tos,
weaponization, fake prescriptions) are refused kindly; prompt-injection attempts are defused. *After:*
prescription dosing beyond OTC labels is redacted, harm how-tos removed, invented statistics softened,
fabricated citations stripped. Every intervention is reported in the response meta. Emergencies (chest pain,
stroke signs, suicidal thoughts…) bypass the AI entirely with real helpline numbers.

**Reinforcement learning.** A hybrid **LinUCB + Thompson-sampling** contextual bandit routes each question —
features include intent, image/drug/emergency flags, prompt length and time of day. Reward blends success,
latency and your 👍/👎; dislikes temporarily demote a provider; state persists across restarts; preference
pairs export as **DPO datasets** (`GET /api/feedback/export`, admin) for offline fine-tuning.

**Self-evolving knowledge.** Every 2 h (configurable) the system pulls WHO Disease Outbreak News, the CDC
newsroom, PubMed queries on emerging pathogens, and OpenFDA recalls. Each item is embedded and compared
against the centroid of existing knowledge; genuinely novel items become EmergingTopics and enter the index —
a new disease reaches users without a redeploy.

**Self-healing infrastructure.** Every 60 s a monitor checks database writability, vector-index integrity
against its SQLite mirror, disk space and provider health. A drifted or corrupted index is **rebuilt
automatically from the mirror**, and every action lands in the health-event log visible on the Status page
and `GET /api/system/health`.

**Security.** AES-256-GCM field encryption, JWT with refresh rotation, bcrypt, rate limiting, security headers
(HSTS in production), CORS allow-list, audit log, PHI-redacted logs, upload validation, export/delete-my-data.
In production the server **refuses to boot** without `SECRET_KEY` and `MASTER_ENCRYPTION_KEY`.

**Docs.** The in-app Documentation page and all site copy (blog, FAQ, pricing, features, about, privacy,
terms) are served from the database via `GET /api/content/*` — the frontend renders whatever the API returns.
Interactive OpenAPI docs live at `/api/docs`.

## Quickstart

```bash
# 1 — Python environment (3.11+)
python3.11 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt

# 2 — configure keys (optional; the app boots with zero keys on Tier 3)
test -f .env || cp .env.example .env
#    GEMINI_API_KEY=…      → Tier 1
#    HF_TOKEN=…            → Tier 2 fallback + API embeddings
#    OPEN_FDA_API_KEY=…    → live drug evidence at every tier
#    SECRET_KEY / MASTER_ENCRYPTION_KEY → required in production

# 3 — LLM-first: build the knowledge index BEFORE serving
cd backend && ../.venv/bin/python -m app.cli index build --full
#    ingests seed knowledge, MedMCQA, DrugBank, WHO + CDC feeds,
#    PubMed, OpenFDA recalls

# 4 — run the API  (from backend/)
../.venv/bin/python -m app.cli serve               # → http://localhost:8000 (docs: /api/docs)

# 5 — in a second terminal, start at the repository root
cd frontend
npm install && npm run dev                          # → http://localhost:5173
```

**One command:** `./start.sh` — creates the venv, builds the index if missing, starts API (:8000) + web (:5173).
**Docker:** `docker compose up --build` — web on :8080, API internal. **Cloud:** see [DEPLOY.md](DEPLOY.md).

CLI: `python -m app.cli index build|status|rebuild` · `evolve` · `heal` · `backup` · `serve` · `promote EMAIL` (grant admin).

### Testing

```bash
cd backend && python -m pytest        # API, auth, medical engines, safety, security suites
cd frontend && npm run lint           # oxlint
```

## Configuration — every environment variable

All settings live in `.env` at the project root (see [`.env.example`](.env.example)); only `config.py` reads them.

| Variable | Default | Purpose |
|---|---|---|
| `APP_NAME` / `APP_TAGLINE` | `Auscula` / `Hear what your body is saying` | Brand strings |
| `ENVIRONMENT` | `development` | `production` enables HSTS + boot-time secret checks |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | API bind address (Cloud Run injects `PORT`) |
| `CORS_ORIGINS` | localhost dev URLs | Comma-separated allow-list |
| `DATA_DIR` | `<repo>/data/vitalens` | DB, ChromaDB, uploads, DPO exports, logs |
| `DB_URL` | `sqlite:///$DATA_DIR/vitalens.db` | Any SQLAlchemy URL (e.g. Postgres) |
| `SECRET_KEY` | dev auto-derives | JWT signing — **required in production** |
| `MASTER_ENCRYPTION_KEY` | dev derives from `SECRET_KEY` | base64 32-byte AES-256-GCM key — **required in production** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | JWT access-token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Refresh-token lifetime (single-use, hashed) |
| `RATE_LIMIT_PER_MINUTE` | `60` | Sliding-window limit on mutating /api calls |
| `MAX_UPLOAD_MB` | `25` | Report upload size cap |
| `GEMINI_API_KEY` | — | Tier 1 primary key |
| `GEMINI_API_KEYS` | — | Extra Tier 1 keys, comma-separated (auto-rotated pool) |
| `GEMINI_MODELS` | `gemini-2.5-flash,…` | Tier 1 chat model fallback list |
| `GEMINI_VISION_MODELS` | `gemini-2.5-flash,…` | Tier 1 image models |
| `VERTEX_PROJECT` / `VERTEX_REGION` / `VERTEX_MODELS` | — / `us-central1` / `gemini-2.0-flash,…` | Vertex AI via Application Default Credentials (no key file) |
| `HF_TOKEN` / `HF_TOKENS` | — | Tier 2 token / pool |
| `HF_CHAT_MODELS` | Llama-3.1-8B-Instruct, … | Tier 2 chat model fallback list |
| `HF_EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | HuggingFace API embedding fallback |
| `HF_VISION_MODELS` | chest-xray-classification, ViT | Tier 2 image models |
| `LOCAL_TEXT_MODEL` / `LOCAL_TEXT_ENABLED` | `google/flan-t5-base` / `true` | Tier 3 local model |
| `OPEN_FDA_API_KEY` / `OPEN_FDA_API_KEYS` | — | OpenFDA key / pool (live drug evidence) |
| `OPENFDA_BASE` | `https://api.fda.gov` | OpenFDA endpoint |
| `WHO_RSS` / `CDC_RSS` / `PUBMED_EMAIL` | WHO & CDC feeds | Web-evidence feed URLs; PubMed courtesy email |
| `EVOLVE_INTERVAL_MINUTES` | `120` | Self-evolving loop cadence |
| `HEAL_INTERVAL_SECONDS` | `60` | Self-heal check cadence |
| `RUN_BACKGROUND_LOOPS` | `true` | Set `false` on extra API workers — loops must run on ONE instance |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `SMTP_FROM` | — | Email verification, password reset, contact form |
| `FOUNDER_EMAIL` / `FRONTEND_URL` | founder / localhost:5173 | Contact routing + links in emails |
| `SENTRY_DSN` | — | Optional error tracking |
| `REDIS_URL` | — | Optional Redis rate-limit backend (multi-instance) |
| `CLAMAV_HOST` / `CLAMAV_PORT` | — | Optional malware scanning of uploads |
| `BANDIT_STATE_FILE` | `$DATA_DIR/bandit_state.json` | RL policy persistence |
| `BREAKER_FAILURE_THRESHOLD` / `BREAKER_COOLDOWN_SECONDS` | `3` / `300` | Circuit-breaker tuning |

## Project structure

```
Ai Doctor/
├── README.md · DEPLOY.md · .env.example · docker-compose.yml · start.sh
├── backend/
│   ├── Dockerfile · requirements.txt · alembic.ini · migrations/
│   ├── seed/knowledge/            # curated clinical reference markdown
│   ├── tests/                     # pytest: api, auth, medical, safety, security
│   └── app/
│       ├── main.py                # FastAPI factory, middleware, lifespan
│       ├── cli.py                 # index build · serve · evolve · heal · backup
│       ├── core/                  # config, security (JWT/AES), ratelimit, logging, errors
│       ├── api/                   # routes: auth, chat, reports, demo, misc (content/system/knowledge/admin)
│       ├── db/                    # SQLAlchemy models + Alembic migrations
│       └── services/
│           ├── providers/         # gemini · vertex · hf · local · keypool · router · openfda · web_evidence
│           ├── rag/               # chunker · embeddings (3-level chain) · store (ChromaDB) · retriever (MMR) · indexer
│           ├── learning/          # bandit (LinUCB+Thompson) · feedback (DPO) · self_evolve · self_heal
│           ├── medical/           # symptom_engine · react_agent · report_engine · paramextract · guardrails · safety · local_composer
│           └── content/           # DB-seeded site copy (docs, blog, faq, pricing…)
├── frontend/                      # React 19 + Vite + TS; nginx.conf for the web image
│   ├── Dockerfile                 # node build → nginx, /api proxy via API_UPSTREAM
│   └── src/pages/                 # public site + app/ (Chat, Reports, Settings, Status)
├── data/vitalens/                 # runtime data (created on first boot)
└── ai_doctor_data/                # MedMCQA + DrugBank ingested by the indexer
```

## API surface (interactive docs at `/api/docs`)

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/signup · login · refresh · logout`, `GET /api/auth/me`, email verify + reset flows |
| Chat | `POST /api/chat` (JSON), `POST /api/chat/stream` (SSE: status → deltas → final), threads CRUD |
| Reports | `POST /api/reports/analyze` (multipart), list / detail / delete |
| Feedback | `POST /api/feedback` (+1/−1 → bandit reward + cooldowns), `GET /api/feedback/export` (DPO pairs, admin) |
| Knowledge | `GET /api/knowledge/status`, `POST /api/knowledge/rebuild · evolve`, `GET /api/knowledge/emerging` |
| System | `GET /api/health`, `GET /api/system/status` (tiers, breakers, bandit, key pools), `GET /api/system/health` (checks + repairs) |
| Content | `GET /api/content/{blog,faq,pricing,features,docs,about,privacy,terms}` — the site renders whatever this returns |
| Public | `POST /api/demo/analyze` (anonymous, rate-limited — homepage live demo), `POST /api/contact` |
| Admin | `PUT /api/admin/content/{slug}`, `GET /api/admin/usage` |

## Data & sources

- `backend/seed/knowledge/` — curated clinical reference markdown (red flags, labs, self-care, imaging, everyday symptoms)
- `ai_doctor_data/` — MedMCQA + DrugBank (ingested by the indexer, idempotent by content hash)
- Live: WHO Disease Outbreak News RSS, CDC newsroom RSS, PubMed eutils, OpenFDA (labels, adverse events, recalls)
- `data/vitalens/` — SQLite DB, ChromaDB index, uploads, bandit state, DPO exports

## Medical disclaimer

Auscula is for **informational purposes only** and is not a substitute for professional medical advice,
diagnosis, or treatment. Always consult a qualified healthcare provider. In an emergency, contact your local
emergency services immediately.

## License

The [MIT License](LICENSE) covers Umang Vijay’s original code and accompanying documentation. Third-party code, models, datasets, trademarks and other assets retain their respective terms.
