from decimal import Decimal

from app.gateway.base import (
    ChargeRequest,
    ChargeResult,
    GatewayRejectedError,
    RefundResult,
)


class SandboxGateway:
    """Детерминированная эмуляция шлюза для тестов и локальной разработки.

    Правила:
      * customer == "fail" или payment_method == "fail" -> отказ;
      * payment_method == "pending" -> платёж требует подтверждения (redirect);
      * amount > limit -> превышен лимит;
      * иначе -> успех.
    """

    name = "sandbox"

    def __init__(self, limit: Decimal = Decimal("3000")) -> None:
        self.limit = limit

    async def charge(self, request: ChargeRequest) -> ChargeResult:
        provider_payment_id = f"sbx-{request.payment_id}"

        if request.customer.strip().lower() == "fail" or request.payment_method == "fail":
            return ChargeResult(
                status="failed",
                provider_payment_id=provider_payment_id,
                failure_reason="card declined (sandbox: customer/payment_method=fail)",
            )

        if request.payment_method == "pending":
            return ChargeResult(
                status="pending",
                provider_payment_id=provider_payment_id,
                confirmation_url=request.return_url
                or f"https://sandbox.local/pay/{request.payment_id}",
            )

        if request.amount > self.limit:
            return ChargeResult(
                status="failed",
                provider_payment_id=provider_payment_id,
                failure_reason=(
                    f"payment limit exceeded: {request.amount} > {self.limit} (sandbox)"
                ),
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
