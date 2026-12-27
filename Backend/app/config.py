from pydantic_settings import BaseSettings, SettingsConfigDict

# The placeholder secrets that shipped in compose/.env.example. If one of these
# (or nothing usable) is configured, security.py generates a random key and
# persists it next to the database instead of signing tokens with a public value.
INSECURE_SECRET_KEYS = {"", "dev-secret-key-change-me", "change-me-to-a-long-random-string"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SECRET_KEY: str = "dev-secret-key-change-me"
    DATABASE_URL: str = "sqlite:///./data/pocketman.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    JWT_ALGORITHM: str = "HS256"

    # Set to false to stop new sign-ups (existing users can still log in).
    ALLOW_REGISTRATION: bool = True

    # Brute-force protection for login (per username and per client IP).
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_IP_MAX_ATTEMPTS: int = 30
    LOGIN_WINDOW_SECONDS: int = 15 * 60
    REGISTER_IP_MAX: int = 10
    REGISTER_WINDOW_SECONDS: int = 60 * 60

    # Largest CSV accepted by POST /api/transactions/import.
    MAX_IMPORT_BYTES: int = 5 * 1024 * 1024

    # Largest Money Manager backup (.mmbak) accepted, as uploaded and once
    # unzipped. Keep MMBAK_MAX_UPLOAD_BYTES in step with nginx.conf.
    MMBAK_MAX_UPLOAD_BYTES: int = 20 * 1024 * 1024
    MMBAK_MAX_DB_BYTES: int = 100 * 1024 * 1024

    # AI assistants (MCP). The public address of this instance, e.g.
    # https://pocketman.example.com. Leave empty to work it out from each
    # request (Host + X-Forwarded-Proto, which nginx passes through).
    PUBLIC_URL: str = ""
    # Set to false to turn the /mcp endpoint and OAuth for AI assistants off.
    MCP_ENABLED: bool = True
    OAUTH_ACCESS_TOKEN_MINUTES: int = 60
    OAUTH_REFRESH_TOKEN_DAYS: int = 30
    OAUTH_CODE_SECONDS: int = 300
    # Accept https client_id URLs (Client ID Metadata Documents), the way
    # Claude and ChatGPT identify themselves. Dynamic registration works either way.
    OAUTH_ALLOW_CLIENT_METADATA_URLS: bool = True
    OAUTH_REGISTER_IP_MAX: int = 20
    OAUTH_REGISTER_WINDOW_SECONDS: int = 60 * 60

    # App directories. OPENAI_APPS_CHALLENGE is the token the OpenAI dashboard
    # shows when it verifies this domain; it is served as plain text at
    # /.well-known/openai-apps-challenge (404 while empty).
    OPENAI_APPS_CHALLENGE: str = ""
    # Shown on /privacy, /terms and in directory listings. CONTACT_EMAIL is
    # optional; without it people are pointed to SUPPORT_URL.
    CONTACT_EMAIL: str = ""
    SUPPORT_URL: str = "https://github.com/HamidMusayev/Pocketman/issues"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
