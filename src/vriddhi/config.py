"""
Application configuration using Pydantic settings.

Supports loading from environment variables and .env files.
"""

from decimal import Decimal
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Database connection settings."""

    model_config = SettingsConfigDict(env_prefix="DB_")

    host: str = "localhost"
    port: int = 5432
    user: str = "tensor_user"
    password: SecretStr = SecretStr("tensor_secret")
    name: str = "vriddhi"
    pool_size: int = 10
    max_overflow: int = 20
    pool_timeout: int = 30
    pool_recycle: int = 1800  # Recycle connections after 30 minutes
    pool_pre_ping: bool = True  # Verify connection health before use
    echo: bool = False

    # SSL settings
    ssl_mode: Literal["disable", "allow", "prefer", "require", "verify-ca", "verify-full"] = (
        "prefer"
    )
    ssl_ca_cert: str | None = None  # Path to CA certificate

    # Query settings
    statement_timeout: int = 30000  # 30 seconds in milliseconds
    connect_timeout: int = 10  # Connection timeout in seconds

    @property
    def url(self) -> str:
        """Synchronous database URL."""
        base_url = (
            f"postgresql://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.name}"
        )
        params = []
        if self.ssl_mode != "disable":
            params.append(f"sslmode={self.ssl_mode}")
        if self.ssl_ca_cert:
            params.append(f"sslrootcert={self.ssl_ca_cert}")
        if self.connect_timeout:
            params.append(f"connect_timeout={self.connect_timeout}")

        if params:
            base_url += "?" + "&".join(params)
        return base_url

    @property
    def async_url(self) -> str:
        """Asynchronous database URL for asyncpg."""
        base_url = (
            f"postgresql+asyncpg://{self.user}:{self.password.get_secret_value()}"
            f"@{self.host}:{self.port}/{self.name}"
        )
        # asyncpg uses different SSL parameter format
        params = []
        if self.ssl_mode in ["require", "verify-ca", "verify-full"]:
            params.append("ssl=true")
        if params:
            base_url += "?" + "&".join(params)
        return base_url

    @property
    def engine_options(self) -> dict:
        """SQLAlchemy engine options for production."""
        return {
            "pool_size": self.pool_size,
            "max_overflow": self.max_overflow,
            "pool_timeout": self.pool_timeout,
            "pool_recycle": self.pool_recycle,
            "pool_pre_ping": self.pool_pre_ping,
            "echo": self.echo,
            "connect_args": {
                "command_timeout": self.statement_timeout / 1000,  # Convert to seconds
            },
        }


class RedisSettings(BaseSettings):
    """Redis connection settings."""

    model_config = SettingsConfigDict(env_prefix="REDIS_")

    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: SecretStr | None = None
    ssl: bool = False
    socket_timeout: int = 5
    decode_responses: bool = True

    @property
    def url(self) -> str:
        """Redis connection URL."""
        auth = f":{self.password.get_secret_value()}@" if self.password else ""
        protocol = "rediss" if self.ssl else "redis"
        return f"{protocol}://{auth}{self.host}:{self.port}/{self.db}"


class CelerySettings(BaseSettings):
    """Celery task queue settings."""

    model_config = SettingsConfigDict(env_prefix="CELERY_")

    broker_url: str = "redis://localhost:6379/1"
    result_backend: str = "redis://localhost:6379/2"
    task_serializer: str = "json"
    result_serializer: str = "json"
    accept_content: list[str] = ["json"]
    timezone: str = "Asia/Kolkata"
    enable_utc: bool = True
    task_track_started: bool = True
    task_time_limit: int = 600  # 10 minutes max per task
    worker_prefetch_multiplier: int = 1
    worker_concurrency: int = 4


class JWTSettings(BaseSettings):
    """JWT authentication settings."""

    model_config = SettingsConfigDict(env_prefix="JWT_")

    secret_key: SecretStr = SecretStr("your-super-secret-jwt-key-change-in-production")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7


class GoogleOAuthSettings(BaseSettings):
    """Google OAuth2 settings."""

    # Read from .env like SecuritySettings, so credentials don't have to be
    # exported into the shell for local development.
    model_config = SettingsConfigDict(
        env_prefix="GOOGLE_",
        env_file=(".env", ".env.local"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    client_id: str = ""
    client_secret: SecretStr = SecretStr("")
    redirect_uri: str = "http://localhost:8000/api/v1/auth/google/callback"

    # Google OAuth endpoints
    auth_uri: str = "https://accounts.google.com/o/oauth2/v2/auth"
    token_uri: str = "https://oauth2.googleapis.com/token"
    userinfo_uri: str = "https://www.googleapis.com/oauth2/v3/userinfo"

    # Scopes for user info
    scopes: list[str] = ["openid", "email", "profile"]

    @property
    def is_configured(self) -> bool:
        """Check if Google OAuth is properly configured."""
        return bool(self.client_id and self.client_secret.get_secret_value())


class SecuritySettings(BaseSettings):
    """Security-related settings."""

    model_config = SettingsConfigDict(
        env_prefix="SECURITY_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Encryption key for sensitive data (PAN, bank details)
    encryption_key: SecretStr = SecretStr("your-32-byte-encryption-key-here!")

    # CORS settings - stored as comma-separated string, converted to list
    allowed_origins_str: str = (
        "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001"
    )
    allowed_methods: list[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    allowed_headers: list[str] = ["*"]

    @property
    def allowed_origins(self) -> list[str]:
        """Parse comma-separated origins into list."""
        return [origin.strip() for origin in self.allowed_origins_str.split(",") if origin.strip()]

    # Rate limiting
    rate_limit_requests: int = 100
    rate_limit_window_seconds: int = 60
    optimization_rate_limit: int = 10  # Optimization requests per minute

    # Require a verified email before connecting a broker or running an
    # optimization. When no email provider is configured the verification link
    # is written to the logs, so this can stay on in development too.
    require_email_verification: bool = True


class DataIngestionSettings(BaseSettings):
    """Settings for market data ingestion."""

    model_config = SettingsConfigDict(env_prefix="DATA_")

    # Yahoo Finance settings
    yahoo_request_timeout: int = 30
    yahoo_max_retries: int = 3

    # NSE data settings
    nse_base_url: str = "https://www.nseindia.com"
    nse_request_timeout: int = 30
    nse_max_retries: int = 3

    # AMFI NAV feed URL
    amfi_nav_url: str = "https://www.amfiindia.com/spages/NAVAll.txt"
    amfi_request_timeout: int = 60

    # FII/DII data
    nsdl_base_url: str = "https://www.fpi.nsdl.co.in"

    # Data sync schedule (cron expressions)
    price_sync_cron: str = "0 18 * * 1-5"  # 6 PM IST weekdays
    nav_sync_cron: str = "0 22 * * 1-5"  # 10 PM IST weekdays
    fii_dii_sync_cron: str = "0 20 * * 1-5"  # 8 PM IST weekdays


class TensorNetworkSettings(BaseSettings):
    """Settings for tensor network computations."""

    model_config = SettingsConfigDict(env_prefix="TENSOR_")

    # MPS settings
    default_physical_dim: int = 40  # Number of return bins
    default_bond_dim: int = 32  # Bond dimension (accuracy vs speed tradeoff)
    max_bond_dim: int = 64

    # Return discretization
    return_min: float = -0.15  # -15% (circuit breaker limit)
    return_max: float = 0.15  # +15%

    # Optimization settings
    max_dmrg_sweeps: int = 10
    convergence_tolerance: float = 1e-6

    # Performance
    use_float64: bool = True
    parallel_contractions: bool = True


class TransactionCostSettings(BaseSettings):
    """Statutory transaction costs on Indian equity trades."""

    model_config = SettingsConfigDict(env_prefix="TAX_")

    # Decimal, not float -- these multiply money.
    stt_delivery_rate: Decimal = Decimal("0.001")  # 0.1%
    stamp_duty_rate: Decimal = Decimal("0.00015")  # 0.015%
    gst_rate: Decimal = Decimal("0.18")  # 18% on brokerage
    exchange_fee_rate: Decimal = Decimal("0.0000345")  # NSE transaction charges


# NOTE: Capital gains rates, exemption limits, holding periods and the
# grandfathering date are NOT configuration. They are statute, they change by
# date of transfer, and they live in vriddhi.tax.rules. Do not reintroduce them
# here -- an env-var override would silently misstate a user's tax liability.


class FirebaseSettings(BaseSettings):
    """Firebase settings for push notifications."""

    model_config = SettingsConfigDict(env_prefix="FIREBASE_")

    # Service account credentials (JSON file path or JSON string)
    credentials_path: str | None = None
    credentials_json: SecretStr | None = None
    project_id: str | None = None

    # FCM settings
    fcm_enabled: bool = True
    fcm_dry_run: bool = False  # For testing without actually sending

    # Notification defaults
    default_ttl_seconds: int = 86400  # 24 hours
    android_priority: Literal["normal", "high"] = "high"
    ios_priority: Literal["5", "10"] = "10"  # APNs priority

    @property
    def is_configured(self) -> bool:
        """Check if Firebase is properly configured."""
        return bool(self.credentials_path or self.credentials_json)


class SMSSettings(BaseSettings):
    """SMS provider settings for OTP verification."""

    model_config = SettingsConfigDict(env_prefix="SMS_")

    provider: Literal["msg91", "twilio", "disabled"] = "disabled"

    # MSG91 settings
    msg91_auth_key: SecretStr | None = None
    msg91_sender_id: str = "TENSOR"
    msg91_template_id: str | None = None
    msg91_route: str = "4"  # Transactional route

    # Twilio settings
    twilio_account_sid: str | None = None
    twilio_auth_token: SecretStr | None = None
    twilio_phone_number: str | None = None
    twilio_verify_service_sid: str | None = None

    # OTP settings
    otp_length: int = 6
    otp_expiry_seconds: int = 300  # 5 minutes
    otp_max_attempts: int = 3
    otp_resend_cooldown_seconds: int = 60

    @property
    def is_configured(self) -> bool:
        """Check if SMS provider is properly configured."""
        if self.provider == "msg91":
            return bool(self.msg91_auth_key)
        elif self.provider == "twilio":
            return bool(self.twilio_account_sid and self.twilio_auth_token)
        return False


class EmailSettings(BaseSettings):
    """Email settings for OTP and notifications."""

    model_config = SettingsConfigDict(env_prefix="EMAIL_")

    provider: Literal["smtp", "sendgrid", "ses", "disabled"] = "disabled"

    # SMTP settings
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_use_tls: bool = True

    # SendGrid settings
    sendgrid_api_key: SecretStr | None = None

    # AWS SES settings
    ses_region: str = "ap-south-1"
    ses_access_key_id: str | None = None
    ses_secret_access_key: SecretStr | None = None

    # Email defaults
    from_email: str = "noreply@vriddhi.app"
    from_name: str = "Vriddhi"

    # OTP settings (same as SMS for consistency)
    otp_expiry_seconds: int = 300
    otp_max_attempts: int = 3

    # Email verification settings
    verification_token_expiry_hours: int = 24
    require_verification_for_login: bool = False  # Set True in production

    # Password reset settings
    password_reset_token_expiry_hours: int = 1

    @property
    def is_configured(self) -> bool:
        """Check if email provider is properly configured."""
        if self.provider == "smtp":
            return bool(self.smtp_username and self.smtp_password)
        elif self.provider == "sendgrid":
            return bool(self.sendgrid_api_key)
        elif self.provider == "ses":
            return bool(self.ses_access_key_id and self.ses_secret_access_key)
        return False


class GrowwSettings(BaseSettings):
    """Groww API settings for portfolio integration."""

    model_config = SettingsConfigDict(
        env_prefix="BROKER_GROWW_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Groww API credentials
    api_key: str = ""
    api_secret: str = ""  # JWT token for authentication

    # API endpoints
    base_url: str = "https://api.groww.in"
    holdings_endpoint: str = "/v1/user/holdings/stocks"
    positions_endpoint: str = "/v1/user/positions"
    profile_endpoint: str = "/v1/user/profile"
    funds_endpoint: str = "/v1/user/funds"

    # Request settings
    request_timeout: int = 30
    max_retries: int = 3

    @property
    def is_configured(self) -> bool:
        """Check if Groww credentials are properly configured."""
        return bool(self.api_key and self.api_secret)


class BrokerSettings(BaseSettings):
    """Broker API credentials for OAuth and trading.

    Currently only Groww is enabled. Zerodha and Upstox are disabled.
    """

    model_config = SettingsConfigDict(
        env_prefix="BROKER_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Zerodha Kite Connect. These are app-level credentials from your Kite
    # Connect app; each user then authorises through it and receives their own
    # access token, which Kite expires every morning.
    zerodha_api_key: str = ""
    zerodha_api_secret: SecretStr = SecretStr("")

    @property
    def zerodha_configured(self) -> bool:
        """True when the Kite Connect app credentials are present."""
        return bool(self.zerodha_api_key and self.zerodha_api_secret.get_secret_value())

    # Upstox (DISABLED)
    # upstox_client_id: str = ""
    # upstox_client_secret: str = ""

    # Groww - Active broker integration
    groww_api_key: str = ""
    groww_api_secret: str = ""

    @property
    def is_groww_configured(self) -> bool:
        """Check if Groww credentials are configured."""
        return bool(self.groww_api_key and self.groww_api_secret)


class SmallcaseSettings(BaseSettings):
    """Smallcase Gateway settings for broker OAuth integration.

    Register at https://gateway.smallcase.com to get credentials.
    Supports 17+ Indian brokers including Groww, Zerodha, Upstox, etc.
    """

    model_config = SettingsConfigDict(
        env_prefix="SMALLCASE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Gateway credentials (obtained from Smallcase)
    gateway_name: str = ""  # Your unique gateway identifier
    gateway_secret: str = ""  # API secret for authentication
    jwt_secret: str = ""  # Secret for signing JWT tokens

    # Callback URL for broker connection
    callback_url: str = "http://localhost:3000/settings/brokers/callback"

    @property
    def is_configured(self) -> bool:
        """Check if Smallcase Gateway is properly configured."""
        return bool(self.gateway_name and self.gateway_secret and self.jwt_secret)


class IndianMarketSettings(BaseSettings):
    """Indian market-specific settings."""

    model_config = SettingsConfigDict(env_prefix="MARKET_")

    # Trading hours (IST)
    market_open: str = "09:15"
    market_close: str = "15:30"
    pre_open_start: str = "09:00"
    pre_open_end: str = "09:08"

    # Timezone
    timezone: str = "Asia/Kolkata"

    # Circuit breaker limits
    circuit_breaker_levels: list[float] = [0.05, 0.10, 0.15, 0.20]

    # Settlement
    settlement_days: int = 1  # T+1

    # Default stock universe (Nifty 200 approximate)
    default_universe_size: int = 200

    # The single source of truth for the risk-free rate, roughly the RBI repo
    # rate. Sharpe ratios computed anywhere in the app must use this one value:
    # it was previously hardcoded as 0.06 in three places, 0.065 in two others,
    # and omitted entirely from the optimizer's own metrics, so the numbers on
    # different screens could not be compared with each other.
    risk_free_rate: float = 0.065

    # Trading days per year, for annualising daily returns and volatility.
    trading_days_per_year: int = 252


class Settings(BaseSettings):
    """Main application settings aggregating all sub-settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "Vriddhi"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    api_version: str = "v1"
    base_url: str = "http://localhost:8000"  # Base URL for OAuth callbacks

    # Nested settings
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    celery: CelerySettings = Field(default_factory=CelerySettings)
    jwt: JWTSettings = Field(default_factory=JWTSettings)
    google: GoogleOAuthSettings = Field(default_factory=GoogleOAuthSettings)
    security: SecuritySettings = Field(default_factory=SecuritySettings)
    data_ingestion: DataIngestionSettings = Field(default_factory=DataIngestionSettings)
    tensor: TensorNetworkSettings = Field(default_factory=TensorNetworkSettings)
    transaction_costs: TransactionCostSettings = Field(
        default_factory=TransactionCostSettings
    )
    market: IndianMarketSettings = Field(default_factory=IndianMarketSettings)
    firebase: FirebaseSettings = Field(default_factory=FirebaseSettings)
    sms: SMSSettings = Field(default_factory=SMSSettings)
    email: EmailSettings = Field(default_factory=EmailSettings)
    brokers: BrokerSettings = Field(default_factory=BrokerSettings)
    groww: GrowwSettings = Field(default_factory=GrowwSettings)
    smallcase: SmallcaseSettings = Field(default_factory=SmallcaseSettings)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level is valid."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        v = v.upper()
        if v not in valid_levels:
            raise ValueError(f"Invalid log level: {v}. Must be one of {valid_levels}")
        return v

    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.environment == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.environment == "production"


@lru_cache
def get_settings() -> Settings:
    """Get cached application settings."""
    return Settings()


# Convenience function for accessing settings
settings = get_settings()
