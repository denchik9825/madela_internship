import os
from dataclasses import dataclass


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    return int(raw) if raw else default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw else default


@dataclass(frozen=True)
class Settings:
    provider: str
    gateway_url: str
    gateway_secret: str
    gateway_timeout: float
    retry_attempts: int
    retry_wait_min: float
    retry_wait_max: float
    sandbox_network_error_rate: float
    sandbox_payment_error_rate: float
    webhook_secret: str


def get_settings() -> Settings:
    return Settings(
        provider=os.getenv("PAYMENT_PROVIDER", "sandbox").strip().lower(),
        gateway_url=os.getenv("PAYMENT_GATEWAY_URL", "https://api.stripe.com").rstrip("/"),
        gateway_secret=os.getenv("PAYMENT_GATEWAY_SECRET", ""),
        gateway_timeout=_env_float("PAYMENT_GATEWAY_TIMEOUT", 10.0),
        retry_attempts=_env_int("PAYMENT_RETRY_ATTEMPTS", 3),
        retry_wait_min=_env_float("PAYMENT_RETRY_WAIT_MIN", 0.3),
        retry_wait_max=_env_float("PAYMENT_RETRY_WAIT_MAX", 5.0),
        sandbox_network_error_rate=_env_float(
            "PAYMENT_SANDBOX_NETWORK_ERROR_RATE", 0.05
        ),
        sandbox_payment_error_rate=_env_float(
            "PAYMENT_SANDBOX_PAYMENT_ERROR_RATE", 0.10
        ),
        webhook_secret=os.getenv("PAYMENT_WEBHOOK_SECRET", ""),
    )


settings = get_settings()
