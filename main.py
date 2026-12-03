import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message

# Включи логирование, чтобы видеть ошибки и активность в консоли
logging.basicConfig(level=logging.INFO)

# Берем токен из переменной окружения BOT_TOKEN.
# Для быстрого теста можно временно заменить на строку вида "123456:ABC-DEF..."
BOT_TOKEN = os.getenv("BOT_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН_ОТ_BOTFATHER")

dp = Dispatcher()


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Привет! Бот запущен и готов отвечать на твои сообщения."
    )


@dp.message(F.text)
async def echo_message(message: Message) -> None:
    # Отвечаем на любое текстовое сообщение
    await message.answer(f"Ты написал: {message.text}")


async def main() -> None:
    if not BOT_TOKEN or BOT_TOKEN == "ВСТАВЬ_СЮДА_ТОКЕН_ОТ_BOTFATHER":
        raise ValueError("Не задан BOT_TOKEN! Укажи токен в переменной окружения или в коде.")

    bot = Bot(token=BOT_TOKEN)

    # Удаляем старые необработанные апдейты при старте и запускаем long polling
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
