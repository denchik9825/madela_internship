import random
from decimal import Decimal

from app.gateway.base import (
    ChargeRequest,
    ChargeResult,
    GatewayRejectedError,
    GatewayUnavailableError,
    RefundResult,
)


class SandboxGateway:
    """Эмуляция шлюза для тестов и локальной разработки.

    Детерминированное правило:
      * payment_method == "pending" -> платёж требует подтверждения (redirect).

    Для остальных платежей имитируются случайные сбои:
      * network_error_rate  — сетевые ошибки шлюза;
      * payment_error_rate  — отказы оплаты.
    По умолчанию 5% и 10% соответственно.
    """

    name = "sandbox"

    def __init__(
        self,
        network_error_rate: float = 0.05,
        payment_error_rate: float = 0.10,
        rng: random.Random | None = None,
    ) -> None:
        for name, value in (
            ("network_error_rate", network_error_rate),
            ("payment_error_rate", payment_error_rate),
        ):
            if not 0.0 <= value <= 1.0:
                raise ValueError(f"{name} must be between 0 and 1")
        if network_error_rate + payment_error_rate > 1.0:
            raise ValueError(
                "network_error_rate + payment_error_rate must not exceed 1"
            )

        self.network_error_rate = network_error_rate
        self.payment_error_rate = payment_error_rate
        self._rng = rng or random.Random()

    async def charge(self, request: ChargeRequest) -> ChargeResult:
        provider_payment_id = f"sbx-{request.payment_id}"

        if request.payment_method == "pending":
            return ChargeResult(
                status="pending",
                provider_payment_id=provider_payment_id,
                confirmation_url=request.return_url
                or f"https://sandbox.local/pay/{request.payment_id}",
            )

        roll = self._rng.random()
        if roll < self.network_error_rate:
            raise GatewayUnavailableError(
                "sandbox: simulated network error"
            )
        if roll < self.network_error_rate + self.payment_error_rate:
            return ChargeResult(
                status="failed",
                provider_payment_id=provider_payment_id,
                failure_reason="card declined (sandbox: simulated payment error)",
            )

        return ChargeResult(status="succeeded", provider_payment_id=provider_payment_id)

    async def refund(
        self, provider_payment_id: str, amount: Decimal, currency: str
    ) -> RefundResult:
        if not provider_payment_id.startswith("sbx-"):
            raise GatewayRejectedError(
                f"sandbox cannot refund unknown provider payment {provider_payment_id}"
            )
        return RefundResult(provider_refund_id=f"sbx-refund-{provider_payment_id}")

    async def get_status(self, provider_payment_id: str) -> ChargeResult:
        return ChargeResult(status="succeeded", provider_payment_id=provider_payment_id)
