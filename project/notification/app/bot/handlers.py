from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

router = Router(name="commands")

@router.message(CommandStart())
async def on_start(message: Message):
    await message.answer("Здесь вы будете получать уведомления")

