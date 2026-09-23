"""Application configuration using pydantic-settings."""

from functools import lru_cache

from pydantic import SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

#: Development-only default for JWT_SECRET_KEY. It is public (it is in the
#: source tree), so it is refused whenever ENVIRONMENT is not "development".
DEV_JWT_SECRET = "dev-only-insecure-jwt-secret-do-not-use-in-production-0123456789abcdef"

#: Every placeholder secret that has ever shipped with this repository. None of
#: them may be used outside development.
INSECURE_JWT_SECRETS = frozenset(
    {
        DEV_JWT_SECRET,
        "dev_secret_key_change_me",  # Phase 2 default in config.py
        "dev_secret_key_please_change",  # Phase 2 default in docker-compose.yml
        "your-secret-key-here",  # Phase 2 placeholder in .env.example
        "replace-me-with-a-long-random-secret",  # Phase 4 placeholder in .env.example
    }
)

#: Any secret containing this marker is a development placeholder, whatever
#: its exact spelling or length (guards against the copies drifting apart).
INSECURE_JWT_SECRET_MARKER = "dev-only-insecure"

#: Minimum acceptable length of a JWT signing secret outside development. An
#: HMAC key should be at least as long as the hash output (RFC 7518 section 3.2).
MIN_JWT_SECRET_LENGTH = {"HS256": 32, "HS384": 48, "HS512": 64}

#: Only symmetric HMAC algorithms are supported: they need nothing but the
#: shared secret. This also rules out the dangerous "none" algorithm.
SUPPORTED_JWT_ALGORITHMS = tuple(MIN_JWT_SECRET_LENGTH)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "postgresql://disaster_user:disaster_pass@localhost:5432/disaster_db"

    # Security / authentication
    # ``SecretStr`` keeps the value out of repr(), logs and validation errors.
    jwt_secret_key: SecretStr = SecretStr(DEV_JWT_SECRET)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    # CORS
    cors_origins: str = "http://localhost:3000"

    # Environment
    environment: str = "development"

    # Logging
    log_level: str = "INFO"

    @field_validator("jwt_algorithm")
    @classmethod
    def _validate_jwt_algorithm(cls, value: str) -> str:
        algorithm = value.strip().upper()
        if algorithm not in SUPPORTED_JWT_ALGORITHMS:
            raise ValueError(
                "JWT_ALGORITHM must be one of: " + ", ".join(SUPPORTED_JWT_ALGORITHMS)
            )
        return algorithm

    @field_validator("jwt_access_token_expire_minutes")
    @classmethod
    def _validate_token_lifetime(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("JWT_ACCESS_TOKEN_EXPIRE_MINUTES must be greater than 0")
        return value

    @model_validator(mode="after")
    def _require_real_secret_outside_development(self) -> "Settings":
        """Fail fast instead of running production with a forgeable secret.

        The error message deliberately never contains the secret itself.
        """
        if self.is_development:
            return self

        secret = self.jwt_secret_key.get_secret_value()
        minimum = MIN_JWT_SECRET_LENGTH[self.jwt_algorithm]
        is_placeholder = (
            secret in INSECURE_JWT_SECRETS or INSECURE_JWT_SECRET_MARKER in secret
        )
        if is_placeholder or len(secret) < minimum:
            raise ValueError(
                "JWT_SECRET_KEY must be set to a random value of at least "
                f"{minimum} characters for {self.jwt_algorithm} when ENVIRONMENT "
                "is not 'development' (placeholder values are not accepted). "
                'Generate one with: python -c "import secrets; '
                'print(secrets.token_urlsafe(64))"'
            )
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a list."""
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.environment.lower() == "development"


@lru_cache()
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
