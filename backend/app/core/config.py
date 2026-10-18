"""Central configuration for Auscula.

Reads from environment / .env at the project root. Every deployment knob
lives here; no other module may read os.environ directly.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]  # backend/app/core -> root


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(PROJECT_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- Brand ----
    app_name: str = "Auscula Vedastra"
    app_tagline: str = "Hear what your body is saying."

    # ---- Runtime ----
    environment: str = "development"  # development | production
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"

    # ---- Data locations ----
    data_dir: str = str(PROJECT_ROOT / "data" / "vitalens")
    db_url: str = ""  # computed default in property

    # ---- Security ----
    secret_key: str = ""  # REQUIRED in production; dev auto-generates a stable local key
    master_encryption_key: str = ""  # base64 32-byte key; dev derives from secret_key
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    rate_limit_per_minute: int = 60
    max_upload_mb: int = 25

    # ---- Tier 1: Gemini — one key OR a pool of many (comma-separated) ----
    gemini_api_key: str = ""
    gemini_api_keys: str = ""  # GEMINI_API_KEYS=k1,k2,k3 — rotated automatically
    gemini_models: str = "gemini-2.5-flash,gemini-2.0-flash,gemini-1.5-flash"
    gemini_vision_models: str = "gemini-2.5-flash,gemini-2.0-flash"

    # ---- Vertex AI (Google Cloud — uses the attached service account, no key file) ----
    vertex_project: str = ""
    vertex_region: str = "us-central1"
    vertex_models: str = "gemini-2.0-flash,gemini-2.5-flash"
    vertex_sa_json: str = ""         # service-account JSON (raw or base64) for Vertex from ANY cloud
    gcs_bucket: str = ""             # optional: archive original uploads to a GCS bucket
    app_version: str = "1.0.0"

    # ---- Tier 2: HuggingFace — one token OR a pool ----
    hf_token: str = ""
    hf_tokens: str = ""
    hf_chat_models: str = "meta-llama/Llama-3.1-8B-Instruct,HuggingFaceH4/zephyr-7b-beta,mistralai/Mistral-7B-Instruct-v0.2"
    hf_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    hf_vision_models: str = "nvidia/chest-xray-classification,google/vit-base-patch16-224"

    # ---- Tier 3: local ----
    local_text_model: str = "google/flan-t5-base"
    local_text_enabled: bool = True

    # ---- OpenFDA ----
    open_fda_api_key: str = ""
    open_fda_api_keys: str = ""
    openfda_base: str = "https://api.fda.gov"

    # ---- Web evidence feeds ----
    who_rss: str = "https://www.who.int/rss-feeds/news-english.xml"
    cdc_rss: str = "https://tools.cdc.gov/api/v2/resources/media/132608.rss"
    pubmed_email: str = "vitalens@example.com"

    # ---- Learning loops ----
    evolve_interval_minutes: int = 120
    heal_interval_seconds: int = 60
    run_background_loops: bool = True  # set false on extra api workers (loops run once)

    # ---- Email (SMTP) ----
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Auscula <no-reply@auscula.app>"
    founder_email: str = "godumang35@gmail.com"
    frontend_url: str = "http://localhost:5173"

    # ---- Observability / infra (all optional) ----
    sentry_dsn: str = ""
    redis_url: str = ""
    clamav_host: str = ""
    clamav_port: int = 3310
    bandit_state_file: str = ""  # computed default
    breaker_failure_threshold: int = 3
    breaker_cooldown_seconds: int = 300

    # ---- Enterprise (all optional; features self-activate when configured) ----
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_bloom: str = ""      # price_xxx for the Bloom plan
    stripe_price_canopy: str = ""     # price_xxx for the Canopy plan
    oidc_issuer: str = ""             # e.g. https://accounts.google.com (OIDC discovery)
    oidc_client_id: str = ""
    oidc_client_secret: str = ""
    oidc_redirect_base: str = ""      # public base URL; callback = {base}/api/auth/oidc/callback
    verifier_agent: str = "auto"      # auto (cloud tiers only) | off — LLM cross-checks answers
    eval_interval_hours: int = 24     # nightly AI quality regression run (0 = off)
    scout_blog: bool = True           # literature scout writes weekly digests into the blog
    db_pool_size: int = 10
    db_max_overflow: int = 20

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_key_list(self) -> list[str]:
        keys = [k.strip() for k in (self.gemini_api_keys or "").split(",") if k.strip()]
        if self.gemini_api_key:
            keys.insert(0, self.gemini_api_key)
        return keys

    @property
    def hf_token_list(self) -> list[str]:
        toks = [k.strip() for k in (self.hf_tokens or "").split(",") if k.strip()]
        if self.hf_token:
            toks.insert(0, self.hf_token)
        return toks

    @property
    def openfda_key_list(self) -> list[str]:
        keys = [k.strip() for k in (self.open_fda_api_keys or "").split(",") if k.strip()]
        if self.open_fda_api_key:
            keys.insert(0, self.open_fda_api_key)
        return keys

    @property
    def gemini_model_list(self) -> list[str]:
        return [m.strip() for m in self.gemini_models.split(",") if m.strip()]

    @property
    def gemini_vision_model_list(self) -> list[str]:
        return [m.strip() for m in self.gemini_vision_models.split(",") if m.strip()]

    @property
    def hf_chat_model_list(self) -> list[str]:
        return [m.strip() for m in self.hf_chat_models.split(",") if m.strip()]

    @property
    def hf_vision_model_list(self) -> list[str]:
        return [m.strip() for m in self.hf_vision_models.split(",") if m.strip()]

    @property
    def resolved_db_url(self) -> str:
        if self.db_url:
            return self.db_url
        return f"sqlite:///{Path(self.data_dir) / 'vitalens.db'}"

    @property
    def resolved_bandit_state_file(self) -> str:
        if self.bandit_state_file:
            return self.bandit_state_file
        return str(Path(self.data_dir) / "bandit_state.json")

    def ensure_dirs(self) -> None:
        root = Path(self.data_dir)
        for sub in ("", "chroma", "uploads", "dpo", "logs", "knowledge"):
            (root / sub).mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not s.secret_key:
        # Dev fallback so the app boots; production must set SECRET_KEY.
        import hashlib

        s.secret_key = "dev-only::" + hashlib.sha256(
            b"vitalens-dev-secret:" + str(PROJECT_ROOT).encode()
        ).hexdigest()
    if s.environment == "production":
        missing = [k for k, v in {
            "SECRET_KEY": s.secret_key.startswith("dev-only::"),
            "MASTER_ENCRYPTION_KEY": not s.master_encryption_key,
        }.items() if v]
        if missing:
            raise RuntimeError(
                f"Refusing to start in production with missing {', '.join(missing)}. "
                "Set real secrets in .env (see .env.example)."
            )
    s.ensure_dirs()
    return s
