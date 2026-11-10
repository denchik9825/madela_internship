import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter, TelegramNetworkError, TelegramServerError, TelegramForbiddenError, \
    TelegramBadRequest, TelegramAPIError
from app.errors import TransientTelegramError, PermanentTelegramError
from app.models.model import Notification
from app.database.db import async_session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import delete, select

SEND_ATTEMPTS = 3

log = logging.getLogger(__name__)

def dedupe_key(routing_key, payload):
    if payload.get("payment_id"):
        identy = f"notification:payment:{payload['payment_id']}"
    else :
        order_id = payload.get("order_id")
        identy = f"notification:order:{order_id}"
    return f"{routing_key}:{identy}"


def money(payload):
    amount = payload.get("amount")
    if amount is None:
        return "--"
    try:
        value = Decimal(str(amount)).quantize(Decimal("0.01"))
    except InvalidOperation:
        return str(amount)
    currency = payload.get("currency")
    return  f"{value:.2f}:{currency}"

def message(routing_key:str, payload:dict):
    order_id = payload.get("order_id")
    if routing_key == "order.completed":
        return f"Заказ #{order_id}, успешно оформлен. Оплата получена, товары зарезервированы"
    if routing_key == "payment.succeeded":
        return (f"Платеж по заказу #{order_id} получен.\n"
                f"Сумма: {money(payload)}\n"
                f"ID платежа: {payload.get('payment_id') or '--'}")
    if routing_key == "payment.failed":
        return (
            f"Платеж по заказу #{order_id} не прошел.\n"
            f"Сумма: {money(payload)}\n"
            f"Причина: {payload.get('failure_reason') or 'не указана'}\n"
        )
    if routing_key == "order.cancelled":
        return (
            f"Заказ #{order_id} отменен.\n"
            f"Резерв снят, товары возвращены на склад"
        )
    raise ValueError(f"Unknown routing key: {routing_key}")

async def send_telegram_message(chat_id:str, text:str, bot:Bot):
    for attempt in range(1, SEND_ATTEMPTS + 1):
        try:
            return await bot.send_message(chat_id, text)
        except TelegramRetryAfter as exc:
            if attempt == SEND_ATTEMPTS:
                raise TransientTelegramError(str(exc)) from exc
            await asyncio.sleep(exc.retry_after)
        except (TelegramNetworkError, TelegramServerError) as exc:
            if attempt == SEND_ATTEMPTS:
                raise TransientTelegramError(str(exc)) from exc
            await asyncio.sleep(attempt)
        except (
                TelegramForbiddenError,
                TelegramBadRequest,
                TelegramAPIError,
        ) as exc:
            raise PermanentTelegramError(str(exc)) from exc
    raise TransientTelegramError("Telegram send attempts exhausted")

async def publish_message(routing_key:str, payload:dict, bot:Bot):
    chat_id = str(payload.get("tg_chat_id") or "").strip()
    if not chat_id:
        log.warning(
            "No tg_chat_id for %s (order_id=%s), skipped",
            routing_key,
            payload.get("order_id"),
        )
        return

    dedup = dedupe_key(routing_key, payload)
    text = message(routing_key, payload)

    async with async_session() as session:
        notification = Notification(
            dedupe_key = dedup,
            event_type = routing_key,
            chat_id = chat_id,
            message = text,
            order_id = payload.get("order_id"),
            user_id = payload.get("user_id"),
            status = "pending",
            payload = payload,
        )
        session.add(notification)
        try:
            await session.flush()
            created_id = notification.id
            await session.commit()
        except IntegrityError:
            await session.rollback()

            existing = await session.scalar(
                select(Notification).where(Notification.dedupe_key == dedup)
            )

            if existing is not None:
                log.info("Duplicate notification skipped: %s", dedup)
                return

            raise

    try:
        telegram_message = await send_telegram_message(chat_id, text, bot)
    except PermanentTelegramError as exc:
        async with async_session() as session:
            row = await session.get(Notification, created_id)
            if row is not None:
                row.status = "failed"
                await session.commit()
        log.error("Permanent Telegram error for %s: %s; message marked failed",
            routing_key,
            exc,)
        return
    except TransientTelegramError:
        async with async_session() as session:
            await session.execute(delete(Notification).where(Notification.id == created_id))
            await session.commit()
        raise
    async with async_session() as session:
        row = await session.get(Notification, created_id)
        if row is not None:
            row.status = "sent"
            row.telegram_message_id = telegram_message.message_id
            row.sent_at = datetime.now(timezone.utc)
            await session.commit()
    log.info("Telegram notification sent | event=%s | chat_id=%s | message_id=%s",
        routing_key,
        chat_id,
        telegram_message.message_id,)