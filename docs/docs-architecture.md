# Auscula — Architecture

Source diagrams for the in-app Documentation page (the frontend fetches site copy from
`GET /api/content/*`; this file is the canonical text to quote). Mirrors the README.

## System overview

Client → FastAPI → guardrails → ReAct medical engines → tier router → providers, RAG and live
evidence, persisted to the database. The learning loops (bandit rewards, self-evolve, self-heal)
run as a side system watching the main path.

```mermaid
flowchart LR
    subgraph Client
        FE["React 19 + Vite + TS\npublic site · app · SSE chat"]
    end
    subgraph API["FastAPI backend"]
        GW["REST + SSE · JWT auth\nrate limiting · CORS"]
        GR["Guardrails\ninput + output"]
        ENGINES["Medical engines\nsymptom · report · vision · ReAct"]
        ROUTER["TierRouter\ncircuit breakers"]
        BANDIT["LinUCB + Thompson bandit"]
        RAG["RAG pipeline\nchunk → embed → retrieve (MMR)"]
        STORE[("ChromaDB\n+ SQLite mirror")]
        DB[("SQLite / SQLAlchemy DB")]
        LIVE["Live evidence\nWHO · CDC · PubMed · OpenFDA"]
    end
    subgraph LEARN["Learning loops (side system)"]
        RL["Bandit rewards + DPO export"]
        EV["Self-evolve (2 h) + novelty detection"]
        HEAL["Self-heal (60 s)"]
    end
    T1["TIER 1 — Gemini API + Vertex AI"]:::tier1
    T2["TIER 2 — HuggingFace"]:::tier2
    T3["TIER 3 — Local models"]:::tier3

    FE --> GW --> GR --> ENGINES
    ENGINES --> RAG --> STORE
    ENGINES --> ROUTER --> BANDIT
    ROUTER --> T1 -->|degraded| T2 -->|no keys| T3
    ENGINES --> LIVE -->|novel topics| RAG
    GW --> DB
    RL <--> BANDIT
    EV <--> STORE
    HEAL <--> STORE
    classDef tier1 fill:#14584a,color:#f6f1e7
    classDef tier2 fill:#3f7d6c,color:#f6f1e7
    classDef tier3 fill:#8a968f,color:#22302b
```

## Chat request data flow

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant API as FastAPI
    participant G as Safety + Guardrails
    participant R as TierRouter + Bandit
    participant K as RAG
    participant E as Live evidence
    participant L as Provider (T1 → T2 → T3)
    participant DB as Encrypted DB

    U->>API: POST /api/chat/stream (JWT)
    API->>G: emergency check → guard_input
    alt emergency
        G-->>U: fixed crisis protocol (no AI)
    else dangerous intent / injection
        G-->>U: refusal / defusal (no AI)
    else normal
        G->>R: defused message
        R->>K: retrieve (MMR) — index + user reports
        R->>E: FDA labels · WHO/CDC · PubMed
        R->>L: generate (strict JSON)
        L-->>R: answer, or fall through to next provider
        R->>G: guard_output (redact, strip fake citations)
        G->>DB: persist + bandit reward
        API-->>U: SSE: status → deltas → final
    end
```

## The three tiers

| Tier | Providers | Active when |
|---|---|---|
| 1 | Gemini API + Vertex AI, HuggingFace, OpenFDA, local | Gemini/Vertex key + credentials healthy |
| 2 | HuggingFace, OpenFDA, local | Gemini missing, failing or out of quota |
| 3 | OpenFDA + local structured composer | No cloud keys at all |

Zero hard failures: per-provider circuit breakers, auto-rotated key pools, and a bandit that
orders providers inside the available tier.

## Feature deep-dives (plain language)

- **Symptom chat** — safety → retrieval (medical index + your reports) → live evidence → LLM
  synthesis against a strict JSON schema → output guardrails → structured answer with triage
  and citations.
- **Report analysis** — text extraction (pdfplumber/PyPDF2/docx) or vision → report-type
  detection → deterministic 43-parameter extractor → trends vs prior reports → LLM synthesis →
  guardrails; the report is indexed for future chat retrieval.
- **Guardrails** — before the LLM: dangerous-intent refusal + prompt-injection defusal; after:
  prescription-dosing redaction, harm how-to removal, invented-statistic softening, fabricated-
  citation stripping. Emergencies bypass the AI entirely.
- **Reinforcement learning** — LinUCB + Thompson bandit (9-dim context) routes each request;
  👍/👎 updates the policy, demotes disliked providers temporarily, exports DPO pairs.
- **Self-evolve** — every 2 h: WHO/CDC/PubMed/FDA ingested; embedding-centroid novelty
  detection flags genuinely new topics into the index without a redeploy.
- **Self-heal** — every 60 s: DB writability, index-vs-mirror integrity (auto-rebuild on
  drift), disk, provider breakers; every repair logged to health events.
- **Security** — AES-256-GCM field encryption, JWT + rotating refresh tokens, bcrypt, rate
  limiting (Redis optional), CORS allow-list, audit log, PHI-redacted logs.

## Deployment at a glance

Docker images for both services (`backend/Dockerfile`, `frontend/Dockerfile` — nginx with an
`/api/` proxy). Recommended: Google Cloud Run for both, Vertex AI via Application Default
Credentials, secrets in Secret Manager, Cloud SQL Postgres via `DB_URL`. Full steps:
[DEPLOY.md](../DEPLOY.md). Compose works on any VM/VPS with TLS in front.
