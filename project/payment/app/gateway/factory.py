from app.config import settings
from app.gateway.base import PaymentGateway
from app.gateway.sandbox import SandboxGateway
from app.gateway.stripe import StripeGateway


def build_gateway(provider: str | None = None) -> PaymentGateway:
    name = (provider or settings.provider).strip().lower()

    if name == "sandbox":
        return SandboxGateway(
            network_error_rate=settings.sandbox_network_error_rate,
            payment_error_rate=settings.sandbox_payment_error_rate,
        )

    if name == "stripe":
        return StripeGateway(
            base_url=settings.gateway_url,
            secret=settings.gateway_secret,
            timeout=settings.gateway_timeout,
            attempts=settings.retry_attempts,
            wait_min=settings.retry_wait_min,
            wait_max=settings.retry_wait_max,
        )

    if name == "yookassa":
        raise ValueError(
            "YooKassa adapter is not implemented yet: API differs from Stripe"
        )

    raise ValueError(f"unknown payment provider: {name}")
