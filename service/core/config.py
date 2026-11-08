"""
Service settings, via pydantic-settings, failing fast on anything invalid.

WHY FAIL FAST MATTERS HERE SPECIFICALLY. This process loads ~2.4 GB of models
during startup. A configuration error discovered after that - a malformed
database URL, a token hash that is not a hash, a negative queue size - wastes
a minute of startup and, behind a load balancer, may have already been sent
traffic. So every value is validated at import of the settings object, before
the lifespan handler touches a model.

Settings are READ-ONLY at runtime: the object is constructed once and cached.
Nothing in a request handler may mutate it, because the cache key includes a
configuration fingerprint and a mid-flight change would make cached answers
unattributable.

The pipeline's own configuration (`src/config.py`) is deliberately NOT merged
into this. That file owns retrieval behaviour and is the subject of measured
results; this one owns how the service is hosted. Keeping them separate is
what stops a service setting from silently changing a retrieval result.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class Settings(BaseSettings):
    """Everything the service reads from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="CONSOLE_",
        extra="ignore",
        frozen=True,
    )

    # ---------------------------------------------------------------- app
    environment: Literal["development", "staging", "production"] = "development"
    service_name: str = "clinicalrag-console"
    api_prefix: str = "/api/v1"
    docs_enabled: bool = Field(
        default=True,
        description=(
            "Serve /docs and /openapi.json. Kept available in production by "
            "default because the generated client is built from the schema, "
            "and a schema nobody can fetch is a schema that drifts."
        ),
    )

    # ------------------------------------------------------------- server
    # Binds all interfaces because the process runs in a container, where
    # 127.0.0.1 would be unreachable from outside it. What limits exposure is
    # the compose topology: only the web container publishes a port, and the
    # API is reachable only on the internal network.
    host: str = "0.0.0.0"  # noqa: S104
    port: int = Field(default=8000, ge=1, le=65535)

    # -------------------------------------------------------- concurrency
    # See docs/adr/0006-concurrency-model.md. Defaults are deliberately small:
    # measured retrieval is ~0.7 s of CPU, so two concurrent requests already
    # saturate a modest container, and a bigger pool would only add queueing
    # that the client experiences as latency.
    max_concurrency: int = Field(default=2, ge=1, le=32)
    queue_max: int = Field(default=8, ge=1, le=256)
    queue_timeout_seconds: float = Field(default=10.0, gt=0, le=120)
    request_timeout_seconds: float = Field(default=120.0, gt=0)

    # ------------------------------------------------------------ database
    database_url: str = Field(
        default="sqlite+pysqlite:///./data/console.db",
        description=(
            "PostgreSQL in any deployed environment. SQLite is permitted for "
            "local development only, and `production` rejects it."
        ),
    )
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_echo: bool = False

    # --------------------------------------------------------------- cache
    redis_url: str | None = None
    cache_enabled: bool = True
    cache_ttl_seconds: int = Field(default=86400, ge=60)

    # ----------------------------------------------------------- security
    viewer_token_hashes: str = Field(
        default="",
        description=(
            "Comma-separated SHA-256 hashes of viewer tokens. Empty means "
            "open viewer mode, which logs a warning at startup."
        ),
    )
    admin_token_hashes: str = Field(
        default="", description="Comma-separated SHA-256 hashes of admin tokens."
    )
    cors_origins: str = Field(
        default="http://localhost:5173",
        description="Comma-separated allowlist. Never '*' when credentials are used.",
    )

    # ------------------------------------------------------- rate limiting
    rate_limit_enabled: bool = True
    rate_limit_query_per_minute: int = Field(default=10, ge=1)
    rate_limit_read_per_minute: int = Field(default=120, ge=1)

    # ------------------------------------------------------------ privacy
    log_question_text: bool = Field(
        default=False,
        description=(
            "OFF by default. See docs/adr/0004-log-privacy.md: the default "
            "stores only a question hash, because users type personal health "
            "information into the box."
        ),
    )
    log_retention_days: int = Field(default=30, ge=1, le=3650)
    retention_job_enabled: bool = True

    # ------------------------------------------------------------- limits
    max_question_chars: int = Field(default=2000, ge=10, le=20000)

    # -------------------------------------------------------- observability
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "console"] = "json"
    metrics_enabled: bool = True

    # ----------------------------------------------------------- validators
    @field_validator("viewer_token_hashes", "admin_token_hashes")
    @classmethod
    def validate_token_hashes(cls, value: str) -> str:
        """Every entry must be a lowercase SHA-256 hex digest.

        This catches the most likely configuration mistake by far: putting the
        PLAINTEXT token in the variable. That would otherwise "work" in the
        sense that nothing errors - and would mean no token ever authenticates,
        because the service compares hashes. Failing at startup is the only way
        the operator finds out before a user does.
        """
        entries = [item.strip() for item in value.split(",") if item.strip()]
        for entry in entries:
            if not _SHA256_RE.match(entry):
                raise ValueError(
                    f"{entry[:12]!r}... is not a lowercase SHA-256 hex digest. "
                    "Configure token HASHES, not tokens: "
                    'python -c "import hashlib,sys;'
                    'print(hashlib.sha256(sys.argv[1].encode()).hexdigest())" MYTOKEN'
                )
        return ",".join(entries)

    @field_validator("cors_origins")
    @classmethod
    def validate_cors(cls, value: str) -> str:
        origins = [item.strip() for item in value.split(",") if item.strip()]
        for origin in origins:
            if origin == "*":
                raise ValueError(
                    "CORS origin '*' is not allowed: the API is called with a "
                    "bearer token, and a wildcard origin with credentials is "
                    "both rejected by browsers and unsafe. List the exact "
                    "origins."
                )
            if not origin.startswith(("http://", "https://")):
                raise ValueError(f"CORS origin {origin!r} must include a scheme")
        return ",".join(origins)

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not re.match(r"^(postgresql|sqlite)(\+\w+)?://", value):
            raise ValueError(
                f"database_url {value[:40]!r} must be a postgresql:// or sqlite:// URL"
            )
        return value

    @model_validator(mode="after")
    def check_environment_consistency(self) -> Settings:
        """Rules that depend on more than one field.

        These exist because each describes a configuration that is *valid* in
        isolation and *wrong* together - the class of mistake that otherwise
        reaches production and is discovered from the outside.
        """
        if self.environment == "production":
            if self.database_url.startswith("sqlite"):
                raise ValueError(
                    "SQLite is for local development only. Set a "
                    "postgresql:// database_url in production: SQLite has no "
                    "concurrent writer story and the query log is written on "
                    "every request."
                )
            if not self.admin_token_hashes:
                raise ValueError(
                    "admin_token_hashes must be set in production. Without it "
                    "the admin endpoints are unreachable, which is safe, but "
                    "it is far more likely to be an oversight than a choice - "
                    "and /admin/reload-index is how an index is rolled back."
                )
            if not self.viewer_token_hashes:
                raise ValueError(
                    "viewer_token_hashes must be set in production: open "
                    "viewer mode would expose the query endpoint, and with it "
                    "the LLM quota, to anyone who finds the URL."
                )
        if self.cache_enabled and self.redis_url is None:
            # Not an error. The cache is optional by design and the service
            # runs without it; saying so at startup prevents the operator
            # concluding the cache is working when every request is a MISS.
            object.__setattr__(self, "cache_enabled", False)
        if self.queue_max < self.max_concurrency:
            raise ValueError(
                f"queue_max ({self.queue_max}) must be at least "
                f"max_concurrency ({self.max_concurrency}): a queue smaller "
                "than the worker count rejects requests the workers are idle "
                "to serve."
            )
        return self

    # --------------------------------------------------------------- views
    @property
    def viewer_hashes(self) -> frozenset[str]:
        return frozenset(h for h in self.viewer_token_hashes.split(",") if h)

    @property
    def admin_hashes(self) -> frozenset[str]:
        return frozenset(h for h in self.admin_token_hashes.split(",") if h)

    @property
    def auth_configured(self) -> bool:
        return bool(self.viewer_hashes or self.admin_hashes)

    @property
    def cors_origin_list(self) -> list[str]:
        return [o for o in self.cors_origins.split(",") if o]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    def sqlite_path(self) -> Path | None:
        if not self.is_sqlite:
            return None
        _, _, tail = self.database_url.partition("///")
        return Path(tail) if tail else None

    def safe_dump(self) -> dict[str, object]:
        """Settings with every secret-bearing value replaced.

        Three fields can carry a secret, and all three are easy to leak by
        accident because none of them LOOKS like a password:

        - `admin_token_hashes` / `viewer_token_hashes` are hashes, not tokens,
          but publishing them hands an attacker an offline target.
        - `database_url` carries the Postgres password inline
          (`postgresql://user:password@host/db`). This is the one that gets
          leaked in practice, because it is printed as "the database URL"
          rather than as a credential.
        - `redis_url` can carry one the same way.

        Anything that wants to log or publish the configuration uses this, so
        there is one place that decides what is safe rather than a judgement
        call at each call site.
        """
        secret_fields = {
            "admin_token_hashes",
            "viewer_token_hashes",
        }
        url_fields = {"database_url", "redis_url"}

        dumped: dict[str, object] = {}
        for name, value in self.model_dump().items():
            if name in secret_fields:
                count = len([h for h in str(value).split(",") if h])
                dumped[name] = f"<{count} configured>"
            elif name in url_fields and value:
                dumped[name] = _strip_url_credentials(str(value))
            else:
                dumped[name] = value
        return dumped


def _strip_url_credentials(url: str) -> str:
    """Replace the userinfo part of a URL with `***`.

    Operates on the string rather than parsing, because a malformed URL must
    still be redacted - a parse failure that falls back to the original value
    would leak exactly the case worth catching.
    """
    scheme, separator, rest = url.partition("://")
    if not separator:
        return url
    if "@" not in rest:
        return url
    _, _, host = rest.rpartition("@")
    return f"{scheme}://***@{host}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """The one settings instance for the process.

    Cached so that every component sees identical values - the cache key's
    configuration fingerprint depends on it, so two different views of the
    settings would produce two different key spaces for the same deployment.
    """
    return Settings()
