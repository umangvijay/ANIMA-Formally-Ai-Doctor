# Deploying Auscula Vedastra — GCP first, then any cloud

The app ships as **two plain containers** (FastAPI API + nginx web), so it runs
on any platform that runs containers. State is externalized: **Postgres** via
`DB_URL`, **Redis** via `REDIS_URL` (rate limiting), Gemini via **API key or
Vertex AI** (ADC on GCP, or a service-account JSON on other clouds).

---

## 1. Google Cloud (recommended path — Gemini via Vertex AI)

### One-time setup

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com aiplatform.googleapis.com \
  secretmanager.googleapis.com sqladmin.googleapis.com

gcloud artifacts repositories create auscula --repository-format=docker --location=us-central1

# runtime service account: Vertex user
gcloud iam service-accounts create auscula-runtime
gcloud projects add-iam-policy-binding YOUR_PROJECT \
  --member="serviceAccount:auscula-runtime@YOUR_PROJECT.iam.gserviceaccount.com" \
  --role="roles/aiplatform.user"

# secrets (never in env files)
printf '%s' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" | \
  gcloud secrets create auscula-secret-key --data-file=-
python3 -c 'import os,base64; print(base64.b64encode(os.urandom(32)).decode())' | \
  gcloud secrets create auscula-master-key --data-file=-
```

### Database

Cloud SQL (Postgres) or any managed Postgres (Neon, Supabase):

```
DB_URL=postgresql+psycopg2://user:pass@host/db
```

The vector index is **self-healing**: on boot, if ChromaDB is empty but the
SQL mirror has rows, the monitor rebuilds it automatically — ephemeral
containers converge without manual steps.

### Build & deploy

```bash
gcloud builds submit --config deploy/cloudbuild.yaml
```

`deploy/cloudbuild.yaml` builds both images, pushes to Artifact Registry and
deploys `auscula-api` (runtime SA + secrets attached) and `auscula-web`
(pointed at the API URL). The web container accepts any `API_UPSTREAM`.

### Gemini via Vertex AI

With `VERTEX_PROJECT=YOUR_PROJECT` (the cloudbuild config sets it), the
TierRouter authenticates through the **attached service account** — no API
keys anywhere. Model list: `VERTEX_MODELS=gemini-2.0-flash,gemini-2.5-flash`.
Running the container **outside** Google (AWS/Azure/Oracle/bare metal)? Set
`VERTEX_SA_JSON` to the service-account JSON (raw or base64) — same code
path, same Vertex models, streaming included.

Optional: `GCS_BUCKET=auscula-uploads` archives original documents so API
instances stay stateless.

---

## 2. AWS

- **Compute:** App Runner or ECS Fargate — push the same two images to ECR.
- **DB:** RDS Postgres → `DB_URL`. **Redis:** ElastiCache → `REDIS_URL`.
- **LLM:** Gemini key pool (`GEMINI_API_KEYS`), or Vertex via `VERTEX_SA_JSON`
  (works from any cloud). Azure OpenAI: add a provider under
  `services/providers/` (the BaseProvider interface is ~3 methods).
- **Secrets:** AWS Secrets Manager → injected as task-definition env.

## 3. Azure

- **Compute:** Container Apps (`az containerapp create`, images from ACR).
- **DB:** Azure Database for Postgres → `DB_URL`. **Redis:** Azure Cache.
- **LLM:** `VERTEX_SA_JSON` or Azure OpenAI via a new provider module.
- **Secrets:** Key Vault references in Container Apps.

## 4. Oracle Cloud

- **Compute:** Container Instances or OKE — same images from OCIR.
- **DB:** OCI Autonomous Postgres → `DB_URL`.
- **LLM:** `GEMINI_API_KEYS` or `VERTEX_SA_JSON`.

## 5. Anything else (Render, Fly.io, Railway, Hetzner, a VPS)

`docker compose up --build` with a managed-Postgres `DB_URL` is the whole
story. Health checks: `/api/health`; metrics: `/metrics` (Prometheus format);
version: `/api/version`.

---

## Production checklist (every cloud)

- [ ] `ENVIRONMENT=production` (enables HSTS; refuses boot without secrets)
- [ ] `SECRET_KEY` + `MASTER_ENCRYPTION_KEY` from a secrets manager
- [ ] `DB_URL` → managed Postgres (backups on)
- [ ] `REDIS_URL` set when running >1 instance
- [ ] `RUN_BACKGROUND_LOOPS=true` on **exactly one** instance
- [ ] `CORS_ORIGINS` + `FRONTEND_URL` → your real domain
- [ ] TLS in front (Cloud Run/LB terminate it; Caddy elsewhere)
- [ ] `VERTEX_PROJECT` (GCP) or `VERTEX_SA_JSON` (elsewhere) for Tier-1 Gemini
