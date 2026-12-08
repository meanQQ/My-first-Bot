import asyncio
import logging
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# Загружаем токен из файла .env
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# Создаем клавиатуру с двумя кнопками
def get_main_menu():
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Узнать цены", callback_data="prices")],
        [InlineKeyboardButton(text="📞 Оставить заявку", callback_data="order")]
    ])
    return keyboard


# Реакция на /start — отправляем текст и прикрепляем кнопки
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        f"Привет, {message.from_user.first_name}! Выбери нужный раздел:",
        reply_markup=get_main_menu()
    )


# Реакция на нажатие кнопки "Узнать цены"
@dp.callback_query(F.data == "prices")
async def show_prices(callback: types.CallbackQuery):
    await callback.message.answer("Наши услуги:\n1. Базовый пакет — 100€\n2. Премиум пакет — 250€")
    await callback.answer()  # убирает часики загрузки на кнопке


# Реакция на нажатие кнопки "Оставить заявку"
@dp.callback_query(F.data == "order")
async def make_order(callback: types.CallbackQuery):
    await callback.message.answer("Напиши свой номер телефона или ник, и менеджер свяжется с тобой!")
    await callback.answer()


async def main():
    print("Бот с кнопками запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())