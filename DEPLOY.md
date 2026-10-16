# Deploying Auscula

Primary path: **Google Cloud Run** (both services, one project, HTTPS and custom domains included).
The same images run anywhere Docker runs — a short section for Docker Compose / any VPS is at the end.

## 0. Configure secrets (one time, local)

```bash
cp .env.example .env
# Required in production:
#   SECRET_KEY=<python3 -c "import secrets;print(secrets.token_urlsafe(48))">
#   MASTER_ENCRYPTION_KEY=<python3 -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())">
#   ENVIRONMENT=production
```

In production the server **refuses to boot** without `SECRET_KEY` and `MASTER_ENCRYPTION_KEY`.

## 1. Google Cloud Run (recommended — Vertex AI native)

On Cloud Run the backend can use **Vertex AI with zero key files**: attach a service account
and set `VERTEX_PROJECT`. The Vertex provider authenticates through Application Default
Credentials (the metadata server) — no JSON key to leak or rotate.

### 1a. Enable APIs and build images

```bash
gcloud auth login
gcloud config set project PROJECT_ID

gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  cloudbuild.googleapis.com secretmanager.googleapis.com aiplatform.googleapis.com \
  sqladmin.googleapis.com

# Artifact Registry repo for both images
gcloud artifacts repositories create vitalens \
  --repository-format=docker --location=us-central1

# Option A — Cloud Build (builds in the cloud, pushes for you)
gcloud builds submit ./backend  --tag us-central1-docker.pkg.dev/PROJECT_ID/vitalens/api:latest
gcloud builds submit ./frontend --tag us-central1-docker.pkg.dev/PROJECT_ID/vitalens/web:latest

# Option B — local buildx then push
docker buildx build --platform linux/amd64 -t us-central1-docker.pkg.dev/PROJECT_ID/vitalens/api:latest  ./backend  --push
docker buildx build --platform linux/amd64 -t us-central1-docker.pkg.dev/PROJECT_ID/vitalens/web:latest ./frontend --push
```

### 1b. Service account + Vertex permission

```bash
gcloud iam service-accounts create vitalens-run --display-name "Auscula runtime"
gcloud projects add-iam-policy-binding PROJECT_ID \
  --member serviceAccount:vitalens-run@PROJECT_ID.iam.gserviceaccount.com \
  --role roles/aiplatform.user          # call Vertex models
# + roles/secretmanager.secretAccessor for the secrets in step 1c
# + roles/cloudsql.client if you use Cloud SQL in step 1e
```

### 1c. Secrets in Secret Manager

```bash
for S in SECRET_KEY MASTER_ENCRYPTION_KEY GEMINI_API_KEYS HF_TOKENS OPEN_FDA_API_KEYS; do
  echo "value-of-$S" | gcloud secrets create vitalens-$S --data-file=-
done
```

A single key per provider also works (`GEMINI_API_KEY`, `HF_TOKEN`, `OPEN_FDA_API_KEY`) —
but Auscula holds **any number of keys per provider** and rotates them automatically: a key
that hits quota (429) is benched for an hour and the same request transparently continues on
the next key. Watch pool health live at `GET /api/system/status` → `tiers.providers[].pool`.

### 1d. Deploy the backend

```bash
gcloud run deploy vitalens-api \
  --image us-central1-docker.pkg.dev/PROJECT_ID/vitalens/api:latest \
  --region us-central1 \
  --allow-unauthenticated \
  --service-account vitalens-run@PROJECT_ID.iam.gserviceaccount.com \
  --min-instances 1 \
  --set-env-vars "ENVIRONMENT=production,VERTEX_PROJECT=PROJECT_ID,VERTEX_REGION=us-central1,CORS_ORIGINS=https://vitalens-web-HASH-uc.a.run.app,FRONTEND_URL=https://vitalens-web-HASH-uc.a.run.app,RUN_BACKGROUND_LOOPS=true" \
  --set-secrets "SECRET_KEY=vitalens-SECRET_KEY:latest,MASTER_ENCRYPTION_KEY=vitalens-MASTER_ENCRYPTION_KEY:latest,GEMINI_API_KEYS=vitalens-GEMINI_API_KEYS:latest,HF_TOKENS=vitalens-HF_TOKENS:latest,OPEN_FDA_API_KEYS=vitalens-OPEN_FDA_API_KEYS:latest"
```

Notes:

- Cloud Run injects `PORT` — the image binds it automatically.
- **Vertex instead of Gemini keys:** with `VERTEX_PROJECT` + the `roles/aiplatform.user`
  grant above, Tier 1 works with no Gemini API key at all. Prefer plain keys? Set
  `GEMINI_API_KEYS` (done via Secret Manager here) and skip `VERTEX_PROJECT`.
- **Background loops need exactly one runner.** `RUN_BACKGROUND_LOOPS=true` starts the
  self-evolve (2 h) and self-heal (60 s) threads. On Cloud Run every replica gets the same
  env vars, so either keep this service at one instance (`--max-instances 1` is fine for
  small deployments — ingestion is idempotent by content hash), or set
  `RUN_BACKGROUND_LOOPS=false` here and trigger cycles from Cloud Scheduler via
  `POST /api/knowledge/evolve` when you scale beyond one instance.
- If you prefer Gemini keys over Vertex, set `GEMINI_API_KEYS` instead of `VERTEX_PROJECT`.

### 1e. Persistent data — Cloud SQL (Postgres)

The Cloud Run filesystem is ephemeral. Auscula talks to the database exclusively through
SQLAlchemy (`DB_URL`), so point it at Cloud SQL Postgres:

```bash
gcloud sql create vitalens-pg --database-version=POSTGRES_15 --region=us-central1
gcloud sql users create vitalens --instance=vitalens-pg --password=...
# add the run backend's connection: gcloud run services update vitalens-api --add-cloudsql-instances PROJECT_ID:us-central1:vitalens-pg
```

then add to the service env vars:

```
DB_URL=postgresql+psycopg://vitalens:PASSWORD@/vitalens?host=/cloudsql/PROJECT_ID:us-central1:vitalens-pg
```

Add `psycopg[binary]` to `backend/requirements.txt` (or bake it into the image) — the base
image ships SQLite support only. Schedule backups: `gcloud sql backups create --instance vitalens-pg`
or enable automated backups. On a plain VM the Docker volume from Compose is enough, plus
`python -m app.cli backup` on a cron/Cloud Scheduler.

### 1f. Deploy the frontend

The web image is nginx serving `dist/` with an `/api/` reverse proxy — `API_UPSTREAM` is
resolved at container start, so one image works on any cloud.

```bash
gcloud run deploy vitalens-web \
  --image us-central1-docker.pkg.dev/PROJECT_ID/vitalens/web:latest \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars "API_UPSTREAM=https://vitalens-api-HASH-uc.a.run.app"
```

SSE chat streaming works through the proxy (buffering is off in `nginx.conf`).

### 1g. Custom domain + HTTPS

```bash
gcloud beta run domain-mappings create --service vitalens-web \
  --domain vitalens.example.com --region us-central1
# then add the DNS records it prints. Cloud Run terminates TLS automatically
# (managed certs); the API already sends HSTS when ENVIRONMENT=production.
```

Update `CORS_ORIGINS` + `FRONTEND_URL` on the API to the final domain.

### 1h. Post-deploy checklist

- [ ] `GET https://<api-url>/api/health` returns `{"status":"ok", …}`
- [ ] `SECRET_KEY` + `MASTER_ENCRYPTION_KEY` come from Secret Manager (service won't boot otherwise)
- [ ] `CORS_ORIGINS` matches the web URL exactly (scheme + host, no trailing slash)
- [ ] Sign up on the web URL → send a chat → the tier chip flips past Tier 3 (Status page)
- [ ] `GET /api/system/health` shows checks ok; `GET /api/system/status` shows provider pools
- [ ] Cloud Scheduler (optional): `POST /api/knowledge/evolve` if loops are disabled on replicas

## 2. Scaling & ops notes

- **Rate limiting is per-instance in memory by default.** Run more than one API replica and
  limits are enforced per replica — set `REDIS_URL` (e.g. Memorystore) to share the sliding
  window across instances. This is implemented: the limiter switches to a Redis fixed-window
  backend when the variable is set.
- **Health checks:** liveness `GET /api/health`; deep checks + self-repair log
  `GET /api/system/health`; tier/pool/bandit telemetry `GET /api/system/status`.
- **Observability:** set `SENTRY_DSN` for error tracking (init is automatic).
- **Uploads:** set `CLAMAV_HOST`/`CLAMAV_PORT` to scan uploads before analysis.
- **Migrations:** Alembic config ships in the image; run `alembic upgrade head` against
  `DB_URL` when upgrading (SQLite dev DBs auto-init).
- **Backups:** `python -m app.cli backup` (DB + uploads) — cron it on VMs; Cloud SQL handles
  its own.

## 3. Deploy anywhere (Docker Compose / any VPS)

```bash
cp .env.example .env   # fill in secrets + ENVIRONMENT=production
docker compose up --build -d     # web on :8080, api internal
```

Compose starts one API instance with `RUN_BACKGROUND_LOOPS=true` and a named volume at
`/data/vitalens`. Scale the API behind a load balancer by running additional replicas with
`RUN_BACKGROUND_LOOPS=false` and (for shared rate limiting) the same `REDIS_URL`.

On a VPS, put TLS in front — Caddy is the one-liner:

```
vitalens.example.com {
    reverse_proxy localhost:8080
}
```

…or nginx with certbot. Either way the web container serves the SPA and proxies `/api/` to
the API container; point `API_UPSTREAM` at wherever the API runs (default `http://api:8000`).
