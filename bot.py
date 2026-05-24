import os
import asyncio
import requests
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
API_URL = "http://127.0.0.1:5000/api"

main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="Мои задачи")],
        [KeyboardButton(text="Привязать аккаунт"), KeyboardButton(text="Отвязать аккаунт")]
    ],
    resize_keyboard=True
)

class LinkState(StatesGroup):
    waiting_for_token = State()

@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer("Привет! Выбери действие на клавиатуре ниже.", reply_markup=main_kb)


@dp.message(F.text == "Мои задачи")
async def get_tasks(message: types.Message):
    response = requests.get(f"{API_URL}/tasks?telegram_id={message.from_user.id}")
    data = response.json()
    
    if data.get("status") == "success":
        tasks = data.get("tasks", [])
        if not tasks:
            await message.answer("У тебя пока нет добавленных задач.")
        else:
            text = "Твои задачи:\n\n"
            for i, t in enumerate(tasks, start=1):
                status = "✅" if t['is_done'] else "❌"
                text += f"{i}. {status} {t['title']}\n"
            
            await message.answer(text)
    else:
        await message.answer(data.get("message", "Сначала привяжи аккаунт на сайте!"))


@dp.message(F.text == "Отвязать аккаунт")
async def unlink_account(message: types.Message):
    payload = {"telegram_id": str(message.from_user.id)}
    response = requests.post(f"{API_URL}/unlink", json=payload)
    await message.answer("Аккаунт успешно отвязан.")

@dp.message(F.text == "Привязать аккаунт")
async def ask_token(message: types.Message, state: FSMContext):
    await message.answer("Введи временный токен с сайта:")
    await state.set_state(LinkState.waiting_for_token)

@dp.message(LinkState.waiting_for_token)
async def process_token(message: types.Message, state: FSMContext):
    token = message.text
    payload = {"token": token, "telegram_id": str(message.from_user.id)}
    response = requests.post(f"{API_URL}/link_telegram", json=payload)
    data = response.json()
    await message.answer(data.get("message", "Ответ сервера"))
    
    await state.clear()

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())