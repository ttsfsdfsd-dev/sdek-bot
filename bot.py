import asyncio
import logging
import os
import re

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("shortener-bot")

BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

# Адреса твого Cloudflare Worker (після деплою)
WORKER_URL = os.environ.get("WORKER_URL", "https://sdek-shortener.ЗАМІНИ.workers.dev")
# Той самий секрет, що прописаний в Worker через `wrangler secret put CREATE_SECRET`
CREATE_SECRET = os.environ.get("CREATE_SECRET", "")

BUTTON_TEXT = "🔗 Згенерувати посилання"

main_keyboard = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=BUTTON_TEXT)]],
    resize_keyboard=True,
)

URL_RE = re.compile(r"https?://[^\s]+")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "Привіт! Натисни кнопку нижче, коли будеш готова кинути посилання.",
        reply_markup=main_keyboard,
    )


@dp.message(F.text == BUTTON_TEXT)
async def ask_for_link(message: Message):
    await message.answer("Скидай посилання, яке потрібно перетворити 👇")


@dp.message(F.text)
async def handle_link(message: Message):
    match = URL_RE.search(message.text or "")
    if not match:
        await message.answer(
            "Це не схоже на посилання. Скинь звичайне посилання (https://...) 👇"
        )
        return

    target_url = match.group(0)

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{WORKER_URL}/create",
                json={"url": target_url},
                headers={"Authorization": f"Bearer {CREATE_SECRET}"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                data = await resp.json()

        if "shortUrl" not in data:
            await message.answer(f"Помилка: {data.get('error', 'невідома помилка')}")
            return

        await message.answer(
            f"Готово ✅\n\n{data['shortUrl']}\n\n(діє 1 годину)",
            reply_markup=main_keyboard,
        )
    except Exception as e:
        log.exception("failed to create short link")
        await message.answer(f"Не вийшло створити посилання: {e}")


async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is not set")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
