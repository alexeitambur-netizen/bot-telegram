import asyncio
import logging
import os
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Message,
)

logging.basicConfig(level=logging.INFO)

# Возьмёт токен из Railway/окружения или подставит запасной
BOT_TOKEN = os.getenv("BOT_TOKEN") or "9226333457:AAHDKANaGN3sMa_WAhtjYvenaqi2DLAhsws"

# Укажи свой канал: например, "@my_channel" или "-1001234567890"
CHANNEL_ID = "@your_channel_username"

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


class PostStates(StatesGroup):
    waiting_for_content = State()
    waiting_for_button_text = State()
    waiting_for_button_url = State()
    waiting_for_confirm = State()


def build_post_keyboard(
    btn_text: Optional[str], btn_url: Optional[str]
) -> Optional[InlineKeyboardMarkup]:
    if not btn_text or not btn_url:
        return None
    button = InlineKeyboardButton(text=btn_text, url=btn_url)
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


def build_confirm_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Опубликовать", callback_data="post_publish"),
                InlineKeyboardButton(text="❌ Отмена", callback_data="post_cancel"),
            ]
        ]
    )


async def send_post_preview(
    chat_id: int, data: dict, with_confirm: bool = True
) -> None:
    text: Optional[str] = data.get("text")
    photo_id: Optional[str] = data.get("photo_id")
    btn_text: Optional[str] = data.get("btn_text")
    btn_url: Optional[str] = data.get("btn_url")
    post_kb = build_post_keyboard(btn_text, btn_url)

    if photo_id:
        await bot.send_photo(
            chat_id=chat_id,
            photo=photo_id,
            caption=text or "",
            reply_markup=post_kb,
        )
    else:
        await bot.send_message(
            chat_id=chat_id,
            text=text or "",
            reply_markup=post_kb,
        )

    if with_confirm:
        await bot.send_message(
            chat_id=chat_id,
            text="Так будет выглядеть пост в канале. Публикуем?",
            reply_markup=build_confirm_keyboard(),
        )


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.set_state(PostStates.waiting_for_content)
    await message.answer(
        "Привет! Скинь текст поста или картинку с подписью — я помогу добавить кнопку и отправить в канал."
    )


@dp.message(PostStates.waiting_for_content)
async def handle_content(message: Message, state: FSMContext) -> None:
    photo_id: Optional[str] = None
    text: Optional[str] = None

    if message.photo:
        photo_id = message.photo[-1].file_id
        text = message.caption
    elif message.text:
        text = message.text
    else:
        await message.answer("Пока поддерживаю текст или фото с подписью. Скинь пост ещё раз.")
        return

    await state.update_data(photo_id=photo_id, text=text)
    await state.set_state(PostStates.waiting_for_button_text)

    skip_kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Без кнопки", callback_data="skip_button")]
        ]
    )
    await message.answer(
        "Напиши текст кнопки (например: «Перейти в канал» или «Забрать бонус»):",
        reply_markup=skip_kb,
    )


@dp.callback_query(PostStates.waiting_for_button_text, F.data == "skip_button")
async def skip_button(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await state.update_data(btn_text=None, btn_url=None)
    await state.set_state(PostStates.waiting_for_confirm)
    data = await state.get_data()
    if callback.message:
        await send_post_preview(callback.message.chat.id, data, with_confirm=True)


@dp.message(PostStates.waiting_for_button_text, F.text)
async def handle_button_text(message: Message, state: FSMContext) -> None:
    btn_text = message.text.strip()
    if not btn_text:
        await message.answer("Текст кнопки не должен быть пустым. Введи текст:")
        return

    await state.update_data(btn_text=btn_text)
    await state.set_state(PostStates.waiting_for_button_url)
    await message.answer(
        "Теперь скинь ссылку для кнопки (начинается с https:// или http:// или https://t.me/...):"
    )


@dp.message(PostStates.waiting_for_button_url, F.text)
async def handle_button_url(message: Message, state: FSMContext) -> None:
    url = message.text.strip()
    if not (url.startswith("https://") or url.startswith("http://")):
        await message.answer(
            "Ссылка должна начинаться с https:// или http://. Попробуй ещё раз:"
        )
        return

    await state.update_data(btn_url=url)
    await state.set_state(PostStates.waiting_for_confirm)
    data = await state.get_data()
    await send_post_preview(message.chat.id, data, with_confirm=True)


@dp.callback_query(PostStates.waiting_for_confirm, F.data == "post_cancel")
async def cancel_post(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer("Отменено")
    await state.clear()
    await state.set_state(PostStates.waiting_for_content)
    if callback.message:
        await callback.message.edit_text("Публикация отменена. Скинь новый пост, когда будешь готов.")


@dp.callback_query(PostStates.waiting_for_confirm, F.data == "post_publish")
async def publish_post(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    data = await state.get_data()

    try:
        await send_post_preview(CHANNEL_ID, data, with_confirm=False)
    except Exception as exc:
        logging.exception("Ошибка отправки в канал: %s", exc)
        if callback.message:
            await callback.message.answer(
                f"Не удалось отправить в канал ({CHANNEL_ID}). Проверь, что бот добавлен в админы с правом публикации и указан верный ID/username канала."
            )
        return

    await state.clear()
    await state.set_state(PostStates.waiting_for_content)
    if callback.message:
        await callback.message.edit_text("Готово! Пост опубликован в канале. Можешь скинуть следующий.")


@dp.message()
async def fallback_handler(message: Message, state: FSMContext) -> None:
    current_state = await state.get_state()
    if current_state is None:
        await cmd_start(message, state)
    else:
        await message.answer("Следуй подсказке выше или нажми /start, чтобы начать заново.")


async def main() -> None:
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
