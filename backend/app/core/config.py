from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "change-me"
MIN_SECRET_CHARS = 32


class Settings(BaseSettings):
    """All settings come from environment variables (or the .env file)."""

    # "development" on your computer, "production" on Render.
    app_env: str = "development"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db: str = "studyroom"

    jwt_secret: str = DEFAULT_SECRET
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7  # 7 days

    cors_origins: str = "http://localhost:5173"

    # Daily reminders by web push (update #13). Empty = reminders switched off.
    # Make the two keys with:  python scripts/generate_vapid_keys.py
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@example.com"  # a contact address push services can use
    cron_secret: str = ""  # cron-job.org sends this to /api/reminders/run

    # Password reset by email (update #15). Empty = switched off. Brevo free plan: 300 emails a day.
    brevo_api_key: str = ""
    mail_from: str = ""  # the sender address you verified in Brevo (e.g. your Gmail)
    mail_from_name: str = "Study Room"
    frontend_url: str = ""  # your website address, used in the reset link (e.g. https://my-studyroom.netlify.app)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @property
    def password_reset_enabled(self) -> bool:
        return bool(self.brevo_api_key and self.mail_from and self.frontend_url)

    @property
    def push_enabled(self) -> bool:
        return bool(self.vapid_public_key and self.vapid_private_key)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


def check_settings(s: Settings) -> None:
    """Stop the server at startup if a setting is unsafe. Raises RuntimeError with a clear message."""
    origins = s.cors_origin_list
    if "*" in origins:
        raise RuntimeError("CORS_ORIGINS must list your website address(es), not '*'")
    if not s.is_production:
        return
    if s.jwt_secret == DEFAULT_SECRET or len(s.jwt_secret) < MIN_SECRET_CHARS:
        raise RuntimeError(
            f"JWT_SECRET must be at least {MIN_SECRET_CHARS} random characters in production. "
            'Generate one with: python -c "import secrets; print(secrets.token_hex(32))"'
        )
    if not origins:
        raise RuntimeError("CORS_ORIGINS must contain your website address in production")


settings = Settings()
