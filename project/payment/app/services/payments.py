import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.gateway.base import (
    ChargeRequest,
    GatewayDeclinedError,
    GatewayError,
    GatewayUnavailableError,
    PaymentGateway,
)
from app.models.payment import Payment
from app.schemas.payment import PaymentCreate

log = logging.getLogger(__name__)

FAILURE_REASON_MAX = 500


class PaymentNotFoundError(Exception):
    """Платёж с таким id не найден."""


class PaymentStateError(Exception):
    """Платёж находится в состоянии, в котором операция невозможна."""


class IdempotencyConflictError(Exception):
    """Idempotency-Key уже использован с другим телом запроса."""


class PaymentService:
    def __init__(self, session: AsyncSession, gateway: PaymentGateway) -> None:
        self.session = session
        self.gateway = gateway

    async def create(
        self, payload: PaymentCreate, idempotency_key: str
    ) -> tuple[Payment, bool]:
        """Создаёт платёж и проводит его через шлюз.

        Возвращает (payment, created). created=False означает повторный запрос
        с тем же Idempotency-Key и тем же телом: платёж не создаётся заново,
        шлюз повторно не вызывается.
        """
        payment_id = uuid.uuid4()
        request_hash = self._fingerprint(payload)

        # Вставка с ON CONFLICT: гонка двух одинаковых запросов разрешается
        # на уровне unique-индекса, а не в приложении.
        statement = (
            pg_insert(Payment)
            .values(
                id=payment_id,
                user_id = payload.user_id,
                tg_chat_id = payload.tg_chat_id,
                order_id=payload.order_id,
                customer=payload.customer,
                amount=payload.amount,
                currency=payload.currency,
                status="pending",
                provider=self.gateway.name,
                idempotency_key=idempotency_key,
                request_hash=request_hash,
            )
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
            .returning(Payment.id)
        )
        created_id = (await self.session.execute(statement)).scalar_one_or_none()

        # Коммитим ДО вызова шлюза: строка pending должна пережить падение
        # процесса между списанием и записью результата.
        await self.session.commit()

        if created_id is None:
            existing = await self._get_by_idempotency_key(idempotency_key)
            if existing is None:
                # Строку успели удалить между конфликтом и чтением.
                raise IdempotencyConflictError(
                    "idempotency key conflict, retry the request"
                )
            if not self._same_request(existing, payload, request_hash):
                raise IdempotencyConflictError(
                    "Idempotency-Key was already used with a different request body"
                )
            return existing, False

        payment = await self.session.get(Payment, created_id)
        if payment is None:
            raise PaymentNotFoundError("payment disappeared after insert")

        await self._charge(payment, payload)
        return payment, True

    async def refund(self, payment_id: uuid.UUID) -> tuple[Payment, bool]:
        """Полный возврат. Повторный вызов идемпотентен.

        Возвращает (payment, changed): changed=False — возврат уже был сделан,
        событие payment.refunded повторно не публикуется.
        """
        payment = (
            await self.session.execute(
                select(Payment).where(Payment.id == payment_id).with_for_update()
            )
        ).scalar_one_or_none()

        if payment is None:
            raise PaymentNotFoundError(f"payment {payment_id} not found")

        if payment.status == "refunded":
            # Возврат уже сделан: отдаём сохранённый результат.
            await self.session.commit()
            return payment, False

        if payment.status != "succeeded" or not payment.provider_payment_id:
            raise PaymentStateError(
                f"cannot refund payment in status {payment.status!r}"
            )

        # Строка заблокирована до коммита: параллельный refund встанет в очередь
        # и после разблокировки увидит status='refunded'.
        try:
            result = await self.gateway.refund(
                payment.provider_payment_id, payment.amount, payment.currency
            )
        except GatewayDeclinedError:
            log.warning("refund declined for payment %s", payment.id)
            raise
        except GatewayError:
            log.exception("refund failed for payment %s", payment.id)
            raise

        payment.status = "refunded"
        payment.provider_refund_id = result.provider_refund_id
        payment.refunded_at = datetime.now(timezone.utc)
        await self.session.commit()
        return payment, True

    async def get(self, payment_id: uuid.UUID) -> Payment:
        payment = await self.session.get(Payment, payment_id)
        if payment is None:
            raise PaymentNotFoundError(f"payment {payment_id} not found")
        return payment

    async def _charge(self, payment: Payment, payload: PaymentCreate) -> None:
        request = ChargeRequest(
            user_id= payment.user_id,
            tg_chat_id= payment.tg_chat_id,
            payment_id=payment.id,
            amount=payment.amount,
            currency=payment.currency,
            customer=payment.customer,
            description=payload.description or f"Order {payment.order_id}",
            payment_method=payload.payment_method,
            return_url=payload.return_url,
            metadata={"order_id": payment.order_id},
        )

        try:
            result = await self.gateway.charge(request)
        except GatewayDeclinedError as exc:
            await self._mark_failed(payment, str(exc))
            return
        except GatewayUnavailableError as exc:
            log.warning("gateway unavailable for payment %s: %s", payment.id, exc)
            await self._mark_failed(payment, f"gateway unavailable: {exc}")
            return
        except GatewayError as exc:
            log.exception("gateway rejected payment %s", payment.id)
            await self._mark_failed(payment, f"gateway error: {exc}")
            return

        payment.provider_payment_id = result.provider_payment_id or None
        payment.confirmation_url = result.confirmation_url
        payment.status = result.status
        if result.status == "succeeded":
            payment.paid_at = datetime.now(timezone.utc)
        if result.status == "failed":
            payment.failure_reason = self._reason(
                result.failure_reason or "payment failed"
            )
        await self.session.commit()

        log.info(
            "payment %s order=%s status=%s provider=%s",
            payment.id,
            payment.order_id,
            payment.status,
            payment.provider,
        )

    async def _mark_failed(self, payment: Payment, reason: str) -> None:
        payment.status = "failed"
        payment.failure_reason = self._reason(reason)
        await self.session.commit()

    async def _get_by_idempotency_key(self, key: str) -> Payment | None:
        return (
            await self.session.execute(
                select(Payment).where(Payment.idempotency_key == key)
            )
        ).scalar_one_or_none()

    @staticmethod
    def _same_request(
        payment: Payment, payload: PaymentCreate, request_hash: str
    ) -> bool:
        if payment.request_hash is not None:
            return payment.request_hash == request_hash
        # Строки, созданные до появления request_hash: сравниваем сохраняемые поля.
        return (
            payment.order_id == payload.order_id
            and payment.customer == payload.customer
            and payment.currency == payload.currency
            and payment.amount == payload.amount
        )

    @staticmethod
    def _fingerprint(payload: PaymentCreate) -> str:
        """Стабильный хеш тела: порядок ключей и формат Decimal нормализованы."""
        canonical = json.dumps(
            {
                "order_id": payload.order_id,
                "customer": payload.customer,
                "amount": str(payload.amount.quantize(Decimal("0.01"))),
                "currency": payload.currency,
                "description": payload.description,
                "payment_method": payload.payment_method,
                "return_url": payload.return_url,
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    @staticmethod
    def _reason(reason: str) -> str:
        return reason[:FAILURE_REASON_MAX]
