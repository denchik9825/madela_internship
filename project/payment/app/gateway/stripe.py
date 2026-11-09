from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import httpx
from tenacity import (
    AsyncRetrying,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.gateway.base import (
    ChargeRequest,
    ChargeResult,
    GatewayDeclinedError,
    GatewayRejectedError,
    GatewayUnavailableError,
    RefundResult,
)

DECLINED_CODES = {
    "card_declined",
    "expired_card",
    "insufficient_funds",
    "authentication_required",
}


def _is_retryable(exc: BaseException) -> bool:
    """Повторяем только сетевые сбои, 429 и 5xx. Decline/4xx — сразу наружу."""
    return isinstance(
        exc, (httpx.TransportError, httpx.TimeoutException, GatewayUnavailableError)
    )


class StripeGateway:
    """Адаптер Stripe-совместимого API (тестовый режим).

    Работает с PaymentIntent/Refund. ЮKassa имеет другой формат запросов,
    для неё нужен отдельный адаптер с тем же интерфейсом.
    """

    name = "stripe"

    def __init__(
        self,
        base_url: str,
        secret: str,
        timeout: float = 10.0,
        attempts: int = 3,
        wait_min: float = 0.3,
        wait_max: float = 5.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.secret = secret
        self.timeout = timeout
        self.attempts = attempts
        self.wait_min = wait_min
        self.wait_max = wait_max

    def _headers(self, idempotency_key: str | None = None) -> dict[str, str]:
        headers = {"Authorization": f"Bearer {self.secret}"}
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        return headers

    async def _do_request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        async with httpx.AsyncClient(
            base_url=self.base_url, timeout=self.timeout
        ) as client:
            try:
                response = await client.request(method, path, **kwargs)
            except httpx.TransportError as exc:
                # Сеть/timeout: tenacity повторит, а сервис получит единый тип.
                raise GatewayUnavailableError(
                    f"gateway transport error: {exc}"
                ) from exc
            except httpx.HTTPError as exc:
                raise GatewayRejectedError(f"gateway client error: {exc}") from exc

        if response.status_code == 429 or response.status_code >= 500:
            raise GatewayUnavailableError(
                f"gateway {response.status_code}: {response.text[:300]}"
            )
        return response

    async def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(self.attempts),
            wait=wait_exponential(min=self.wait_min, max=self.wait_max),
            retry=retry_if_exception(_is_retryable),
            reraise=True,
        ):
            with attempt:
                return await self._do_request(method, path, **kwargs)
        raise AssertionError("unreachable")

    @staticmethod
    def _minor_units(amount: Decimal) -> int:
        return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    @staticmethod
    def _json(response: httpx.Response) -> dict[str, Any]:
        try:
            data = response.json()
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def _raise_for_error(self, response: httpx.Response, body: dict[str, Any]) -> None:
        error = body.get("error") or {}
        message = error.get("message") or response.text[:300] or "gateway error"
        code = error.get("code") or error.get("type")
        if response.status_code == 402 or code in DECLINED_CODES:
            raise GatewayDeclinedError(message)
        raise GatewayRejectedError(message)

    def _parse_intent(self, response: httpx.Response) -> ChargeResult:
        body = self._json(response)
        if response.status_code >= 400:
            self._raise_for_error(response, body)

        intent_status = body.get("status", "")
        provider_payment_id = body.get("id", "")

        if intent_status == "succeeded":
            return ChargeResult("succeeded", provider_payment_id, raw=body)

        if intent_status in ("requires_payment_method", "canceled"):
            error = body.get("last_payment_error") or {}
            return ChargeResult(
                "failed",
                provider_payment_id,
                failure_reason=error.get("message") or f"payment {intent_status}",
                raw=body,
            )

        redirect = ((body.get("next_action") or {}).get("redirect_to_url") or {})
        return ChargeResult(
            "pending",
            provider_payment_id,
            confirmation_url=redirect.get("url"),
            raw=body,
        )

    async def charge(self, request: ChargeRequest) -> ChargeResult:
        if not self.secret:
            raise GatewayRejectedError("PAYMENT_GATEWAY_SECRET is not set")

        data = {
            "amount": str(self._minor_units(request.amount)),
            "currency": request.currency.lower(),
            "description": request.description or f"Payment {request.payment_id}",
            "metadata[payment_id]": str(request.payment_id),
            "metadata[order_id]": str(request.metadata.get("order_id", "")),
            "automatic_payment_methods[enabled]": "true",
            "confirm": "true",
        }
        if request.payment_method:
            data["payment_method"] = request.payment_method
        if request.return_url:
            data["return_url"] = request.return_url

        response = await self._request(
            "POST",
            "/v1/payment_intents",
            data=data,
            headers=self._headers(idempotency_key=str(request.payment_id)),
        )
        return self._parse_intent(response)

    async def refund(
        self, provider_payment_id: str, amount: Decimal, currency: str
    ) -> RefundResult:
        if not self.secret:
            raise GatewayRejectedError("PAYMENT_GATEWAY_SECRET is not set")

        response = await self._request(
            "POST",
            "/v1/refunds",
            data={
                "payment_intent": provider_payment_id,
                "amount": str(self._minor_units(amount)),
            },
            headers=self._headers(
                idempotency_key=f"refund-{provider_payment_id}"
            ),
        )
        body = self._json(response)
        if response.status_code >= 400:
            self._raise_for_error(response, body)

        return RefundResult(
            provider_refund_id=body.get("id", ""),
            status=body.get("status", "pending"),
            raw=body,
        )

    async def get_status(self, provider_payment_id: str) -> ChargeResult:
        if not self.secret:
            raise GatewayRejectedError("PAYMENT_GATEWAY_SECRET is not set")

        response = await self._request(
            "GET",
            f"/v1/payment_intents/{provider_payment_id}",
            headers=self._headers(),
        )
        return self._parse_intent(response)
