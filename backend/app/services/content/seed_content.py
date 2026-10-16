"""Seed content for the marketing/docs surface. Served dynamically by the API
so the site never hardcodes copy in the frontend bundle. Edit via API or DB.
"""
from __future__ import annotations

BLOG_POSTS = [
    {
        "slug": "how-vitalens-reads-your-blood-report",
        "title": "How Auscula reads a blood report (and what it refuses to do)",
        "excerpt": "A walk through the two-layer engine: deterministic extraction you can verify, then AI reasoning you can question.",
        "body_md": """Every blood report Auscula analyzes passes through **two very different layers**, and understanding the split is the key to trusting (or challenging!) the output.

## Layer 1: deterministic extraction

A rule-based extractor scans the report text for 35+ standard parameters — hemoglobin, HbA1c, LDL, TSH, creatinine and friends. Each match produces a value, a unit, and a status (normal / high / low) computed against reference ranges. This layer never guesses. It either finds a pattern or it doesn't, and its output is shown to you as a table you can check line by line against the PDF.

## Layer 2: AI reasoning on top

The extracted values, the full report text, your **prior reports** (for trends like "HbA1c 6.4 → 5.9 over four months") and relevant knowledge retrieved from the medical index are handed to the language model. It writes the plain-language explanation, flags what deserves a conversation with your doctor, and proposes the questions worth asking.

## What it refuses to do

- It will never tell you to start, stop, or change a medication dose.
- It will never give you a definitive diagnosis — it frames findings as "associated with" or "worth evaluating."
- When the image is low quality or a page didn't parse, it says so instead of improvising.

That combination — verified numbers, then transparent reasoning over them — is the product. The AI explains; the deterministic layer keeps it honest.""",
        "tags": ["reports", "engineering"],
    },
    {
        "slug": "three-tiers-of-intelligence",
        "title": "Three tiers of intelligence: how Auscula stays useful when APIs fail",
        "excerpt": "Gemini → HuggingFace → local models. Why medical software needs a degradation plan, not a spinner.",
        "body_md": """Most AI products die the moment their API provider rate-limits them. Auscula doesn't, because the LLM stack is designed as **tiers**:

| Tier | Uses | When it's active |
|------|------|------------------|
| 1 | Gemini + HuggingFace + OpenFDA + local models | Gemini key present and healthy |
| 2 | HuggingFace + OpenFDA + local models | Gemini missing or quota exhausted |
| 3 | OpenFDA + local models | No cloud keys at all |

## Tier 3 is not a stub

The local tier composes answers from the indexed knowledge base using an extractive synthesis engine — real NLP that ranks sentences by relevance to your question and builds an answer from the retrieved evidence, clearly labeled as offline mode. It's shorter and more conservative, but it never fabricates and never gives you a canned string.

## A router that learns

Requests are routed by a contextual bandit — a small reinforcement-learned policy that tracks which provider historically performs best for which kind of question, balancing latency, success rate, and your feedback. Circuit breakers demote providers that start failing; the bandit re-promotes them when they recover.

The result: one API, three levels of graceful degradation, zero hard failures.""",
        "tags": ["architecture", "reliability"],
    },
    {
        "slug": "knowledge-that-heals-itself",
        "title": "The knowledge base that heals and evolves itself",
        "excerpt": "Medical knowledge has a half-life. Here's the loop that keeps Auscula current — and watches for diseases that don't have names yet.",
        "body_md": """A medical AI trained once is a medical AI aging in dog years. New variants, revised guidelines, and brand-new diseases appear continuously. Auscula runs **two background loops** to deal with that.

## The self-evolving loop

Every few hours the system pulls the WHO Disease Outbreak News feed, the CDC newsroom, recent PubMed literature, and the latest OpenFDA recalls. Each item is embedded and compared against the centroid of the existing knowledge base. Items that are *too far from anything indexed* are flagged as emerging topics — that's how an outbreak that didn't exist when the product was built still shows up in your answers, cited and linked.

## The self-healing loop

A monitor checks the vector index against its mirrored copy in the database, probes the database writability, watches disk space, and tracks provider circuit breakers. When the vector store drifts or corrupts, the system **rebuilds itself from the mirror** automatically and logs what it did. You can watch all of it on the Status page — because infrastructure you can't see is infrastructure you can't trust.""",
        "tags": ["reliability", "knowledge"],
    },
]

FAQS = [
    {"q": "Is Auscula a replacement for my doctor?", "a": "No — and it's built not to be. Auscula explains symptoms, reports, and health concepts in plain language and tells you when to see a professional. It cannot diagnose, prescribe, or treat. Every answer carries a clear AI disclaimer."},
    {"q": "What kinds of reports can it analyze?", "a": "Blood panels, lipid/thyroid/liver/kidney panels, urine tests, X-rays, CT/MRI reports, pathology and biopsy reports, discharge summaries, prescriptions — as PDF, DOCX, TXT, CSV, or photographed/pasted images. The engine auto-detects the type."},
    {"q": "How does the tier system work?", "a": "Tier 1 (Gemini + HuggingFace + OpenFDA + local) is used when your Gemini key is healthy. If Gemini is missing or quota-exhausted, Tier 2 uses HuggingFace + OpenFDA + local. With no cloud keys at all, Tier 3 still generates grounded answers from local models plus OpenFDA. The Status page shows the active tier live."},
    {"q": "Do you hardcode the medical answers?", "a": "No. Answers are generated per request from retrieved medical knowledge, live WHO/CDC/PubMed/OpenFDA evidence, and your own report history. The only fixed strings are safety disclaimers and emergency protocols."},
    {"q": "Is my data secure?", "a": "Report text and chat content are encrypted at rest with AES-256-GCM. Authentication uses JWT access tokens with rotating refresh tokens and bcrypt password hashing. All requests are rate-limited and access is audit-logged."},
    {"q": "Can it really learn from my feedback?", "a": "Yes. Every thumbs up/down updates a reinforcement-learning routing policy that decides which AI provider handles which kind of question, and contributes to preference datasets used for model improvement."},
    {"q": "What happens when a new disease appears?", "a": "The self-evolving loop monitors WHO outbreak news, CDC updates, PubMed and FDA recalls. Novel topics are detected automatically, ingested into the knowledge index, and surfaced on the Status page — so answers stay current without a redeploy."},
    {"q": "Does it work offline / without API keys?", "a": "Partially. Tier 3 uses local models and the indexed knowledge base, so symptom and report analysis still produces grounded answers — shorter and clearly labeled as offline mode. Live web evidence requires internet."},
    {"q": "Can I delete my data?", "a": "Yes. Settings → Privacy lets you export or permanently delete your reports, chats, and account in one action."},
    {"q": "Is this FDA-approved or a medical device?", "a": "No. Auscula is an informational tool, not a regulated medical device. Always consult a qualified healthcare professional for medical decisions."},
]

PRICING = [
    {
        "plan": "Sprout",
        "price": 0,
        "period": "forever",
        "tagline": "For getting to know your health",
        "features": [
            "50 symptom conversations / month",
            "5 report analyses / month",
            "Tier 3 + shared tier capacity",
            "Encrypted history",
            "Community support",
        ],
        "cta": "Start free",
        "highlight": False,
    },
    {
        "plan": "Bloom",
        "price": 12,
        "period": "per month",
        "tagline": "For people actively managing their health",
        "features": [
            "Unlimited conversations",
            "40 report analyses / month",
            "Priority Tier 1 models",
            "Trend tracking across reports",
            "Live WHO / CDC / FDA evidence",
            "Email support",
        ],
        "cta": "Go Bloom",
        "highlight": True,
    },
    {
        "plan": "Clinic",
        "price": 49,
        "period": "per seat / month",
        "tagline": "For clinics and care teams",
        "features": [
            "Everything in Bloom",
            "Unlimited report analyses",
            "Team workspaces & audit log",
            "API access",
            "Bring your own Gemini / HF keys",
            "Dedicated support",
        ],
        "cta": "Talk to us",
        "highlight": False,
    },
]

FEATURES = [
    {"icon": "chat", "title": "Symptom conversations", "desc": "Describe what you feel in your own words. Get possible causes, what to watch, safe home care, prevention, and clear 'see a doctor when…' triggers."},
    {"icon": "report", "title": "Any-report analysis", "desc": "Blood panels, radiology, pathology, discharge summaries — PDF, DOCX, CSV, or a phone photo. Deterministic extraction plus AI interpretation."},
    {"icon": "trend", "title": "History-aware trends", "desc": "New reports are read against your previous ones: 'HbA1c improving', 'hemoglobin stable', 'creatine trending up — discuss with your doctor.'"},
    {"icon": "globe", "title": "Live evidence, cited", "desc": "Answers link to WHO outbreak notices, CDC updates, PubMed literature, and OpenFDA drug data — retrieved in real time, not baked in."},
    {"icon": "shield", "title": "Encryption by default", "desc": "AES-256-GCM for report and chat content at rest, JWT auth with rotating refresh tokens, audit logs, and PHI-redacted logs."},
    {"icon": "brain", "title": "Routing that learns", "desc": "A reinforcement-learned policy routes each question to the best-performing AI tier, and your feedback keeps training it."},
    {"icon": "pulse", "title": "Self-evolving knowledge", "desc": "WHO, CDC, PubMed and FDA feeds are monitored continuously. Novel topics are auto-detected and indexed — even genuinely new diseases."},
    {"icon": "heart", "title": "Self-healing infrastructure", "desc": "The system watches its own vector index, database, and providers — and repairs them automatically, logging every action to a live Status page."},
]

DOCS_MD = """# Auscula Documentation

Everything in the app, explained in plain language — plus the API reference. All routes are
prefixed with `/api`; interactive OpenAPI docs live at `/api/docs`.

## Architecture — how the system fits together

A request travels one main path and is watched by a side system:

- **Main path:** React client → FastAPI (auth, rate limiting, CORS) → **guardrails** → medical
  engines (symptom chat, report analysis, vision, ReAct agent) → the **TierRouter** → a provider
  generates the answer → output guardrails → encrypted persistence → streamed back.
- **Knowledge:** a RAG pipeline chunks and embeds clinical references, MedMCQA, DrugBank, WHO/CDC
  feeds, PubMed and OpenFDA recalls into **ChromaDB**, mirrored into the database so the
  self-heal loop can rebuild it. Retrieval is vector search + lexical rerank with MMR-style
  diversity, and includes your own prior reports.
- **Live evidence:** OpenFDA drug labels, WHO Disease Outbreak News, the CDC newsroom and PubMed
  are queried per request and cited in answers.
- **Side system (learning loops):** the bandit learns from outcomes and 👍/👎; the self-evolving
  loop ingests WHO/CDC/PubMed/FDA every 2 h with novelty detection; the self-healing monitor
  checks index, database, disk and providers every 60 s and auto-repairs what it can.

```mermaid
flowchart LR
    FE["React client"] --> GW["FastAPI: auth + rate limit"]
    GW --> GR["Guardrails in"] --> ENGINES["Medical engines + ReAct"]
    ENGINES --> RAG["RAG (MMR)"] --> STORE[("ChromaDB + mirror")]
    ENGINES --> ROUTER["TierRouter"] --> BANDIT["LinUCB + Thompson bandit"]
    ROUTER --> T1["Tier 1: Gemini/Vertex"] --> T2["Tier 2: HuggingFace"] --> T3["Tier 3: local"]
    ENGINES --> LIVE["OpenFDA · WHO · CDC · PubMed"] --> RAG
    GW --> DB[("Encrypted DB")]
```

### What happens when you send a chat message

```mermaid
sequenceDiagram
    participant U as User
    participant G as Guardrails
    participant R as Router + Bandit
    participant L as Provider T1 to T2 to T3
    U->>G: message
    G->>G: emergency? crisis protocol (no AI)
    G->>R: normal message
    R->>R: retrieve knowledge + reports, gather live evidence
    R->>L: generate (strict JSON schema)
    L-->>G: answer, or fall through to next provider
    G->>U: redacted answer, triage, citations (SSE stream)
```

### The three tiers

| Tier | Uses | Active when |
|---|---|---|
| 1 | Gemini API + Vertex AI, HuggingFace, OpenFDA, local | Gemini/Vertex credentials healthy |
| 2 | HuggingFace, OpenFDA, local | Gemini missing, failing or out of quota |
| 3 | OpenFDA + local structured composer | No cloud keys at all |

Each provider sits behind a circuit breaker, key pools rotate automatically (a quota-limited key
is benched for an hour and the request continues on the next), and the bandit orders providers
inside the available tier. The result: zero hard failures.

## Feature deep-dives

- **Symptom chat** — describe what you feel in your own words; get causes with proper medical and
  everyday names, definitions, symptoms to watch, safe home care (herbs include botanical names),
  prevention, and graded "see a doctor when…" triggers. On cloud tiers a ReAct agent plans tool
  calls (retrieve → history → OpenFDA → WHO/CDC/PubMed) before answering, max 4 steps.
- **Report analysis** — upload PDF, DOCX, CSV, TXT or a photo of blood panels, radiology,
  pathology, discharge summaries or prescriptions. A deterministic extractor (43 parameter
  patterns) pulls verifiable numbers honoring the ranges printed on your report; AI explains
  abnormalities and joins trends against your previous uploads; the report is indexed so future
  chats can reference it.
- **Guardrails** — before the LLM: dangerous-intent refusal and prompt-injection defusal; after
  it: prescription-dosing redaction, harm how-to removal, invented-statistic softening and
  fabricated-citation stripping. Every intervention is reported in the response meta.
- **Reinforcement learning** — a hybrid LinUCB + Thompson-sampling bandit routes each question
  (intent, image/drug/emergency flags, length, time of day). Your 👍/👎 updates the policy,
  temporarily demotes disliked providers, and exports DPO preference pairs for fine-tuning.
- **Self-evolving knowledge** — every 2 h the loop pulls WHO outbreak news, CDC updates, PubMed
  and FDA recalls; embedding-centroid novelty detection flags genuinely new topics and ingests
  them, so a new disease reaches answers without a redeploy.
- **Self-healing infrastructure** — every 60 s: database writability, vector-index integrity
  against its mirror (auto-rebuild on drift), disk space, provider breakers. Every repair is
  logged and visible on the Status page and `GET /api/system/health`.
- **Security** — AES-256-GCM field encryption for report text and chats, JWT access tokens with
  single-use rotating refresh tokens, bcrypt passwords, rate limiting, strict CORS, security
  headers, audit log, PHI-redacted logs, export/delete-my-data.

## API quickstart

### Authentication

```bash
# Sign up
curl -X POST http://localhost:8000/api/auth/signup \\
  -H "Content-Type: application/json" \\
  -d '{"email":"you@example.com","password":"…","full_name":"You"}'

# Sign in → returns access + refresh tokens
curl -X POST http://localhost:8000/api/auth/login \\
  -H "Content-Type: application/json" \\
  -d '{"email":"you@example.com","password":"…"}'

# Authenticated calls
curl http://localhost:8000/api/chat/threads \\
  -H "Authorization: Bearer <access_token>"
```

Access tokens live 30 minutes; refresh tokens 7 days and rotate on every use.

### Chat (symptom analysis)

```bash
curl -X POST http://localhost:8000/api/chat \\
  -H "Authorization: Bearer <token>" \\
  -H "Content-Type: application/json" \\
  -d '{
    "message": "I have had a dry cough and low fever for 4 days",
    "thread_id": null,
    "profile": {"age": 34, "sex": "female", "conditions": "asthma"}
  }'
```

Response includes `sections` (likely causes, remedies, preventions, when to see a doctor),
`triage`, cited `evidence`, and the `model` block showing which tier answered.

Add `"stream": true` for server-sent events with progressive status + text deltas.

### Reports

```bash
# Upload + analyze any report (PDF, DOCX, TXT, CSV, or image)
curl -X POST http://localhost:8000/api/reports/analyze \\
  -H "Authorization: Bearer <token>" \\
  -F "file=@blood_report.pdf" \\
  -F "note=follow-up from March"

# List history
curl http://localhost:8000/api/reports -H "Authorization: Bearer <token>"

# Fetch one analysis
curl http://localhost:8000/api/reports/<id> -H "Authorization: Bearer <token>"
```

### System & knowledge

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Liveness |
| `GET /api/system/health` | Self-heal report (checks + repairs) |
| `GET /api/system/status` | Active tier, provider breakers, key pools, bandit stats |
| `GET /api/knowledge/status` | Index build progress + sources |
| `POST /api/knowledge/rebuild` | Force a full re-index |
| `POST /api/knowledge/evolve` | Trigger the self-evolving loop now |
| `POST /api/feedback` | Rate an assistant message (+1 / -1) |
| `GET /api/feedback/export` | Export DPO preference pairs (admin) |

## Deployment

Docker images ship for both services. The recommended path is **Google Cloud Run for both**:
backend with Vertex AI via Application Default Credentials (set `VERTEX_PROJECT`, grant the
service account `roles/aiplatform.user` — no key file), secrets in Secret Manager
(`SECRET_KEY`, `MASTER_ENCRYPTION_KEY`, key pools), Cloud SQL Postgres via `DB_URL`, and the
frontend as an nginx image proxying `/api/` to the API. Full step-by-step instructions live in
`DEPLOY.md` at the repository root; `docker compose up --build` runs the same images on any VM.

Operational notes: keep `RUN_BACKGROUND_LOOPS=true` on exactly one API instance (set it false on
extra replicas); set `REDIS_URL` to share rate limiting across instances; liveness is
`GET /api/health`.

## Configuration

All settings live in `.env` at the project root (see `.env.example` for the full annotated
list): `GEMINI_API_KEY(S)`, `HF_TOKEN(S)`, `OPEN_FDA_API_KEY(S)`, `VERTEX_PROJECT`/`VERTEX_REGION`,
`SECRET_KEY`, `MASTER_ENCRYPTION_KEY`, `DB_URL`, `REDIS_URL`, `SENTRY_DSN`, `SMTP_*`,
`FRONTEND_URL`, `RUN_BACKGROUND_LOOPS`. The system starts with **zero keys** (Tier 3) and
upgrades itself as you add them; in production it refuses to boot without real secrets.
"""

ABOUT_MD = """# Why we built Auscula

Health answers shouldn't require a medical degree to read or a search-engine maze to find.
Auscula started from a simple frustration: blood reports arrive as tables of numbers with
no explanation, symptoms get googled into anxiety spirals, and AI tools either hardcode
generic advice or hallucinate with confidence.

## What we believe

- **Real AI, not canned answers.** Every response is generated from retrieved medical
  knowledge, live evidence feeds, and your own history. Nothing is hardcoded.
- **Determinism where it matters.** Numbers in your reports are extracted by verifiable
  rules first, then explained by AI. The two layers keep each other honest.
- **Graceful degradation.** Medical information shouldn't vanish because an API hit its
  quota. Three tiers mean the system keeps working, honestly, at reduced depth.
- **Safety is a feature.** Clear disclaimers, emergency detection, refusal to prescribe,
  and encrypted data by default.
- **Infrastructure you can watch.** The Status page shows the live tier, index health,
  self-heal events, and the emerging-topics feed. No black boxes.

## The name

*Vital* — your vital signs, your vital reports. *Lens* — a focused instrument for seeing
them clearly. Not a crystal ball, not a doctor: a lens.
"""

PRIVACY_MD = """# Privacy Policy

**Last updated: October 2026.** Auscula is operated by Umang Vijay ("we", "us"). This policy explains what we collect, why, and the controls you have. Questions: [godumang35@gmail.com](mailto:godumang35@gmail.com).

## What we collect
- **Account data**: your email (stored encrypted), name, bcrypt-hashed password. We cannot read your password.
- **Health content you give us**: symptom conversations and uploaded reports. Encrypted at rest with AES-256-GCM, used only to answer your requests.
- **Operational data**: request timestamps, plan, daily usage counters (for quotas), audit records of logins and report access. Logs are PHI-redacted automatically.

## What we do NOT do
- We do not sell your data. Ever.
- We do not use your health content for advertising.
- We do not share your reports with third parties except the AI providers required to generate your answer (Gemini/HuggingFace process requests under their own terms; no account linkages are sent).

## AI providers
When you send a message, the text necessary to answer it is processed by our language-model providers (Tier 1: Google Gemini; Tier 2: HuggingFace). Deterministic extraction, quotas, and guardrails run on our own infrastructure.

## Your controls (Settings > Data & privacy)
- **Export**: download your reports and conversation index as JSON at any time.
- **Delete**: permanently remove every report and conversation, then the account.
- **Verification**: verify your email from Settings; unverified accounts can still use the free tier.

## Retention
Your content is kept until you delete it or close your account. Security and audit records are retained for 12 months. Backups rotate.

## Contact
Founder & developer: Umang Vijay — [godumang35@gmail.com](mailto:godumang35@gmail.com) | [LinkedIn](https://www.linkedin.com/in/umangvijay/)
"""

TERMS_MD = """# Terms of Service

**Last updated: October 2026.** By creating an account you agree to these terms.

## 1. What Auscula is
An informational AI system that explains symptoms, health reports, and medical concepts in plain language. **It is not a medical device, not a diagnosis, and not medical advice.** Always consult a qualified healthcare professional. In an emergency, contact local emergency services immediately.

## 2. Accounts
- Provide a valid email; you are responsible for your credentials.
- One person per account; you are responsible for activity under it.
- We may suspend accounts that abuse the service (automated scraping, attempts to harm the system, or misuse described in our safety rules).

## 3. Acceptable use
- No uploading of content you have no right to share.
- No attempts to extract prescription-dosing instructions, harmful instructions, or to bypass safety guardrails.
- No automated access outside the documented API without agreement.

## 4. Plans and billing
Free and paid plans are described on the Pricing page. Daily usage limits are enforced server-side. Paid features activate after payment through our payment provider; taxes may apply.

## 5. AI limitations
AI answers can be wrong or incomplete — every answer carries a disclaimer, citations, and deterministic extraction you can verify. You use outputs at your own discretion and remain responsible for decisions made with a licensed clinician.

## 6. Availability
We target high availability but do not guarantee uninterrupted service. The tiered engine is designed to degrade gracefully rather than fail.

## 7. Liability
To the maximum extent permitted by law, Auscula is provided "as is" without warranties of merchantability or fitness for a particular purpose. We are not liable for medical decisions made without professional consultation.

## 8. Changes
We may update these terms; material changes will be announced on the site. Continued use after changes means acceptance.

## 9. Contact
Umang Vijay — [godumang35@gmail.com](mailto:godumang35@gmail.com) | [LinkedIn](https://www.linkedin.com/in/umangvijay/) | [GitHub](https://github.com/umangvijay)
"""
