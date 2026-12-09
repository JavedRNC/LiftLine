"""Settings, all from environment. No secret ever lives in code."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-secret-do-not-use-in-prod-0000000"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"  # dev | test | prod
    secret_key: str = DEV_SECRET
    database_url: str = "sqlite:///./gym_dev.db"
    cors_origins: str = "http://localhost:3000"
    access_token_minutes: int = 60 * 24 * 7

    # bcrypt cost: 12 for user-chosen, 8 for system-generated temp passwords
    bcrypt_rounds_user: int = 12
    bcrypt_rounds_temp: int = 8

    # Client IP: behind Render's proxy we take the LAST X-Forwarded-For entry. Off by default:
    # without a proxy that appends the real IP, the header is attacker-controlled.
    trust_proxy: bool = False
    # Only honour CF-Connecting-IP when actually behind Cloudflare.
    behind_cloudflare: bool = False

    # Request gate (bulkhead protecting the DB pool) — keep pool+overflow >= 2*max_active
    gate_max_active: int = 8
    gate_wait_seconds: float = 5.0
    gate_max_waiting: int = 64
    db_pool_size: int = 10
    db_max_overflow: int = 10

    # Bootstrap / recovery
    superadmin_login: str | None = None
    superadmin_password: str | None = None
    admin_reset_password: str | None = None  # set, boot once, then REMOVE the var
    seed_demo: bool = False
    demo_password: str | None = None
    # with SEED_DEMO: fill a new demo gym with ~14 months of realistic data (members, payments, classes…)
    demo_showcase: bool = True
    # with SEED_DEMO: wipe and rebuild the showcase gym in every daily job, so dates stay current
    demo_refresh: bool = False

    # Public URL of this API (used in payment links sent to members)
    public_base_url: str = "http://localhost:8000"
    # Fernet key for encrypting per-gym secrets at rest (Razorpay secrets).
    # Generate: python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"
    encryption_key: str | None = None
    # Shared secret for the scheduled daily job (GitHub Actions cron -> POST /api/jobs/daily)
    cron_token: str | None = None

    # Razorpay fallback for single-gym installs (gyms normally store their own keys)
    razorpay_key_id: str | None = None
    razorpay_key_secret: str | None = None
    razorpay_webhook_secret: str | None = None

    # WhatsApp Business (Meta Cloud API). If unset, reminders fall back to one-tap wa.me links.
    whatsapp_token: str | None = None
    whatsapp_phone_number_id: str | None = None
    whatsapp_template: str = "membership_reminder"
    whatsapp_template_lang: str = "en"

    # Cloudinary: cloudinary://<api_key>:<api_secret>@<cloud_name>
    cloudinary_url: str | None = None

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"

    def validate_runtime(self) -> None:
        """Refuse to boot prod with an unsafe configuration."""
        if not self.is_prod:
            return
        if self.secret_key == DEV_SECRET or len(self.secret_key) < 32:
            raise RuntimeError("SECRET_KEY must be set to a random value of >= 32 chars in prod")
        if self.database_url.startswith("sqlite"):
            raise RuntimeError("SQLite is not allowed in prod; set DATABASE_URL to Postgres")
        if "*" in self.cors_list:
            raise RuntimeError("Wildcard CORS is not allowed in prod")
        if self.seed_demo or self.demo_password:
            raise RuntimeError("SEED_DEMO / DEMO_PASSWORD must not be set in prod")
        if not self.encryption_key:
            raise RuntimeError("ENCRYPTION_KEY must be set in prod")
        if not self.public_base_url.startswith("https://"):
            raise RuntimeError("PUBLIC_BASE_URL must be https in prod")


@lru_cache
def get_settings() -> Settings:
    return Settings()
