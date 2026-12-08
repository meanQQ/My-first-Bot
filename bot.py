import asyncio
import os
from collections import defaultdict

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message
from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
LLM_API_KEY = os.getenv("LLM_API_KEY")

if not BOT_TOKEN or not LLM_API_KEY:
    raise RuntimeError("Проверь наличие BOT_TOKEN и LLM_API_KEY в файле .env")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

llm_client = AsyncOpenAI(
    api_key=LLM_API_KEY,
    base_url="https://api.groq.com/openai/v1",
)

MODEL_NAME = "openai/gpt-oss-20b"

SYSTEM_PROMPT = (
    "Ты дружелюбный и чёткий AI-ассистент в Telegram. "
    "Отвечай по делу, структурированно и на языке пользователя. "
    "НИКОГДА не используй LaTeX-разметку (\\[, \\], \\(, \\), \\frac, \\sqrt) "
    "и Markdown-разметку (**, *, #, >). "
    "Для выделения текста используй только базовые HTML-теги Telegram: "
    "<b>жирный</b>, <i>курсив</i>, <code>код</code>. "
    "Формулы пиши обычными символами Юникода: 1/2, √3/2, 60°, x², π."
)

user_histories: dict[int, list[dict[str, str]]] = defaultdict(list)
MAX_HISTORY_MESSAGES = 12


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Привет! Я AI-бот на базе Groq. Напиши любой вопрос — я запомню контекст нашего диалога.\n"
        "Команда /reset очистит историю."
    )


@dp.message(Command("reset"))
async def cmd_reset(message: Message) -> None:
    user_histories[message.from_user.id].clear()
    await message.answer("История диалога очищена. Начнём с чистого листа!")


@dp.message(F.text)
async def handle_ai_message(message: Message) -> None:
    user_id = message.from_user.id
    user_text = message.text.strip()

    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    history = user_histories[user_id]
    history.append({"role": "user", "content": user_text})
    trimmed_history = history[-MAX_HISTORY_MESSAGES:]

    messages_payload = [{"role": "system", "content": SYSTEM_PROMPT}, *trimmed_history]

    try:
        response = await llm_client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages_payload,
            temperature=0.7,
            max_tokens=800,
        )
        reply_text = response.choices[0].message.content or "Пустой ответ от модели."
    except Exception as e:
        history.pop()
        await message.answer(f"Ошибка при запросе к Groq: {e}")
        return

    history.append({"role": "assistant", "content": reply_text})
    user_histories[user_id] = history[-MAX_HISTORY_MESSAGES:]

    for chunk_start in range(0, len(reply_text), 4000):
        chunk = reply_text[chunk_start : chunk_start + 4000]
        try:
            await message.answer(chunk, parse_mode="HTML")
        except Exception:
            await message.answer(chunk)


async def main() -> None:
    print("AI-бот на Groq запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())