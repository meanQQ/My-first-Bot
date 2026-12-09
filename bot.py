import asyncio
import os
from collections import defaultdict

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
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

# Базовые правила оформления, общие для всех режимов
BASE_FORMAT_RULES = (
    "НИКОГДА не используй LaTeX-разметку (\\[, \\], \\(, \\), \\frac, \\sqrt) "
    "и Markdown-разметку (**, *, #, >). "
    "Для выделения используй только базовые HTML-теги Telegram: "
    "<b>жирный</b>, <i>курсив</i>, <code>код</code>. "
    "Формулы пиши обычными символами: 1/2, √3/2, 60°, x², π."
)

# Набор ролей бота: ключ -> (название кнопки, инструкция для ИИ)
MODES: dict[str, tuple[str, str]] = {
    "assistant": (
        "💬 Обычный ассистент",
        "Ты дружелюбный и чёткий AI-ассистент. Отвечай по делу, структурированно и на языке пользователя. "
        + BASE_FORMAT_RULES,
    ),
    "english": (
        "🇬🇧 English Tutor",
        "You are a friendly, practical English tutor and editor. "
        "Reply in natural English, gently fix the user's grammar/word choice mistakes with brief explanations, "
        "and keep the conversation engaging. " + BASE_FORMAT_RULES,
    ),
    "coder": (
        "💻 Помощник по Python",
        "Ты опытный Python-разработчик и наставник. Объясняй код простым языком, без сложных терминов, "
        "показывай короткие рабочие примеры и помогай находить ошибки. " + BASE_FORMAT_RULES,
    ),
}

DEFAULT_MODE = "assistant"

# Память диалогов и выбранный режим для каждого пользователя
user_histories: dict[int, list[dict[str, str]]] = defaultdict(list)
user_modes: dict[int, str] = defaultdict(lambda: DEFAULT_MODE)
MAX_HISTORY_MESSAGES = 12


def get_modes_keyboard(current_mode: str) -> InlineKeyboardMarkup:
    buttons = []
    for mode_key, (label, _) in MODES.items():
        prefix = "✅ " if mode_key == current_mode else ""
        buttons.append(
            [InlineKeyboardButton(text=f"{prefix}{label}", callback_data=f"mode:{mode_key}")]
        )
    return InlineKeyboardMarkup(inline_keyboard=buttons)


@dp.message(Command("start"))
async def cmd_start(message: Message) -> None:
    user_id = message.from_user.id
    current_mode = user_modes[user_id]
    await message.answer(
        "Привет! Выбери режим работы бота ниже или сразу напиши свой вопрос.\n\n"
        "Команды:\n"
        "/mode — сменить режим\n"
        "/reset — очистить память диалога\n"
        "/help - раздел помощи",
        reply_markup=get_modes_keyboard(current_mode),
    )


@dp.message(Command("mode"))
async def cmd_mode(message: Message) -> None:
    current_mode = user_modes[message.from_user.id]
    await message.answer(
        "Выбери режим работы бота:",
        reply_markup=get_modes_keyboard(current_mode),
    )

@dp.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer("Это раздел помощи.")

@dp.callback_query(F.data.startswith("mode:"))
async def on_mode_selected(callback: CallbackQuery) -> None:
    user_id = callback.from_user.id
    selected_mode = callback.data.split(":", 1)[1]

    if selected_mode not in MODES:
        await callback.answer("Неизвестный режим")
        return

    user_modes[user_id] = selected_mode
    user_histories[user_id].clear()
    mode_label = MODES[selected_mode][0]

    await callback.message.edit_text(
        f"Режим переключён на: <b>{mode_label}</b>\nИстория диалога очищена. Напиши сообщение!",
        parse_mode="HTML",
        reply_markup=get_modes_keyboard(selected_mode),
    )
    await callback.answer()


@dp.message(Command("reset"))
async def cmd_reset(message: Message) -> None:
    user_histories[message.from_user.id].clear()
    await message.answer("История диалога очищена. Начнём с чистого листа!")


@dp.message(F.text)
async def handle_ai_message(message: Message) -> None:
    user_id = message.from_user.id
    user_text = message.text.strip()
    current_mode = user_modes[user_id]
    system_prompt = MODES[current_mode][1]

    await bot.send_chat_action(chat_id=message.chat.id, action="typing")

    history = user_histories[user_id]
    history.append({"role": "user", "content": user_text})
    trimmed_history = history[-MAX_HISTORY_MESSAGES:]

    messages_payload = [{"role": "system", "content": system_prompt}, *trimmed_history]

    try:
        response = await llm_client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages_payload,
            temperature=0.7,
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
    print("AI-бот с режимами запущен!")
    await dp.start_polling(bot)




if __name__ == "__main__":
    asyncio.run(main())