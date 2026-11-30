import asyncio
import os
import sys
import subprocess
import sqlite3
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.enums import ParseMode
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
import config

# Настройка логирования
logging.basicConfig(level=logging.INFO)

bot = Bot(token=config.BOT_TOKEN)
dp = Dispatcher()

# --- СОСТОЯНИЯ (FSM) ---
class OrderStates(StatesGroup):
    waiting_for_username = State()
    waiting_for_stars = State()
    waiting_for_rubles = State()

# --- БАЗА ДАННЫХ ---
# ВАЖНО: Если льёшь на хостинг (Amvera), замени везде "aki_stars.db" на "/data/aki_stars.db"
DB_PATH = "aki_stars.db" 

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""CREATE TABLE IF NOT EXISTS users (
                      user_id INTEGER PRIMARY KEY,
                      username TEXT
                      )""")
    cursor.execute("""CREATE TABLE IF NOT EXISTS stats (
                      id INTEGER PRIMARY KEY CHECK (id = 1),
                      total_users INTEGER DEFAULT 0,
                      total_stars INTEGER DEFAULT 0
                      )""")
    cursor.execute("INSERT OR IGNORE INTO stats (id, total_users, total_stars) VALUES (1, 0, 0)")
    conn.commit()
    conn.close()

init_db()

def add_user(user_id, username):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    if not cursor.fetchone():
        cursor.execute("INSERT INTO users (user_id, username) VALUES (?, ?)", (user_id, username))
        cursor.execute("UPDATE stats SET total_users = total_users + 1 WHERE id = 1")
        conn.commit()
    conn.close()

def get_stats():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT total_users, total_stars FROM stats WHERE id = 1")
    res = cursor.fetchone()
    conn.close()
    return res

# --- КЛАВИАТУРЫ ---
def get_main_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="⭐ купить звёзды", callback_data="buy_stars")
    builder.button(text="👤 мой профиль", callback_data="profile")
    builder.button(text="💬 поддержка", url="https://t.me/vkqta")
    builder.adjust(1)
    return builder.as_markup()

def get_recipient_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="👤 покупаю себе", callback_data="buy_self")
    builder.button(text="📣 ввести @username", callback_data="buy_other")
    builder.button(text="🔙 назад", callback_data="back_main")
    builder.adjust(1)
    return builder.as_markup()

def get_amount_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="🌟 ввести количество звёзд", callback_data="input_stars")
    builder.button(text="💵 ввести сумму в рублях", callback_data="input_rubles")
    builder.button(text="🔙 назад", callback_data="buy_stars")
    builder.adjust(1)
    return builder.as_markup()

# --- ХЕНДЛЕРЫ ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    add_user(message.from_user.id, message.from_user.username)
    users, stars = get_stats()
    
    text = (
        "👋 **привет!**\n\n"
        "ты попал в **AKI STARS** — может не лучший, но точно самый комфортный и удобный бот для покупки и заработка звёзд ✨\n\n"
        f"👥 пользователей: **{users}**\n"
        f"⭐ куплено звёзд: **{stars}**"
    )
    
    photo_url = "https://t.me/psychothelic/3"
    await message.answer_photo(photo=photo_url, caption=text, reply_markup=get_main_menu(), parse_mode=ParseMode.MARKDOWN)
    

@dp.callback_query(F.data == "back_main")
async def process_back(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    users, stars = get_stats()
    text = (
        "👋 **привет!**\n\n"
        "ты попал в **AKI STARS** — может не лучший, но точно самый комфортный и удобный бот для покупки и заработка звёзд ✨\n\n"
        f"👥 пользователей: **{users}**\n"
        f"⭐ куплено звёзд: **{stars}**"
    )
    await callback.message.edit_text(text, reply_markup=get_main_menu(), parse_mode=ParseMode.MARKDOWN)
    await callback.answer()

# --- ВЕТКА ПОКУПКИ ---

@dp.callback_query(F.data == "buy_stars")
async def process_buy(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    text = (
        "🔴 **невыданных заказов: 0**\n"
        "⏱ среднее время выдачи: **23 секунды**\n\n"
        "кому покупаем? 🍀\n\n"
        "выбери опцию ниже 👇"
    )
    await callback.message.edit_text(text, reply_markup=get_recipient_menu(), parse_mode=ParseMode.MARKDOWN)
    await callback.answer()

@dp.callback_query(F.data == "buy_self")
async def process_buy_self(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(recipient=callback.from_user.username or callback.from_user.first_name)
    await show_amount_menu(callback, is_message=False)
    await callback.answer()

@dp.callback_query(F.data == "buy_other")
async def process_buy_other(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "напиши юзернейм получателя (например: @username):",
        parse_mode=ParseMode.MARKDOWN
    )
    await state.set_state(OrderStates.waiting_for_username)
    await callback.answer()

@dp.message(OrderStates.waiting_for_username)
async def process_username(message: types.Message, state: FSMContext):
    username = message.text.strip()
    if not username.startswith("@"):
        username = "@" + username
    
    await state.update_data(recipient=username)
    await message.answer(f"✅ Получатель: **{username}**")
    await show_amount_menu(message, is_message=True)
    await state.set_state(None)

async def show_amount_menu(event: types.Message | types.CallbackQuery, is_message=False):
    # ВСТАВЬ СЮДА СВОЮ ССЫЛКУ НА КАРТИНКУ С КУРСОМ
    photo_url = "https://t.me/psychothelic/3" 
    text = "выбери удобный способ ниже 👇"
    
    if is_message:
        await event.answer_photo(photo=photo_url, caption=text, reply_markup=get_amount_menu(), parse_mode=ParseMode.MARKDOWN)
    else:
        await event.message.delete()
        await event.message.answer_photo(photo=photo_url, caption=text, reply_markup=get_amount_menu(), parse_mode=ParseMode.MARKDOWN)

# --- ВВОД КОЛИЧЕСТВА ЗВЁЗД ---

@dp.callback_query(F.data == "input_stars")
async def process_input_stars(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("🌟 введи количество звёзд (только цифры):")
    await state.set_state(OrderStates.waiting_for_stars)
    await callback.answer()

@dp.message(OrderStates.waiting_for_stars)
async def process_stars_amount(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("❌ ошибка. введи число (например, 100):")
        return
    
    stars = int(message.text)
    rubles = round(stars * 1.19, 2)
    data = await state.get_data()
    recipient = data.get("recipient")
    
    await show_final_order(message, recipient, stars, rubles)
    await state.clear()

# --- ВВОД СУММЫ В РУБЛЯХ ---

@dp.callback_query(F.data == "input_rubles")
async def process_input_rubles(callback: types.CallbackQuery, state: FSMContext):
    await callback.message.edit_text("💵 введи сумму в рублях (только цифры):")
    await state.set_state(OrderStates.waiting_for_rubles)
    await callback.answer()

@dp.message(OrderStates.waiting_for_rubles)
async def process_rubles_amount(message: types.Message, state: FSMContext):
    try:
        rubles = float(message.text.replace(",", "."))
    except ValueError:
        await message.answer("❌ ошибка. введи число (например, 125):")
        return
    
    stars = int(rubles / 1.19)
    data = await state.get_data()
    recipient = data.get("recipient")
    
    await show_final_order(message, recipient, stars, rubles)
    await state.clear()

# --- ИТОГОВЫЙ ЭКРАН ОПЛАТЫ ---

async def show_final_order(event: types.Message, recipient, stars, rubles):
    text = (
        f"🧾 **Счёт на оплату**\n\n"
        f"получатель: **{recipient}**\n"
        f"количество: **{stars} ⭐**\n"
        f"к оплате: **{rubles} ₽**\n\n"
        f"нажми кнопку ниже для оплаты."
    )
    
    builder = InlineKeyboardBuilder()
    builder.button(text="💳 оплатить по СБП", url=config.PAYMENT_URL)
    builder.button(text="🔙 отмена", callback_data="back_main")
    builder.adjust(1)
    
    if isinstance(event, types.Message):
        await event.answer(text, reply_markup=builder.as_markup(), parse_mode=ParseMode.MARKDOWN)
    else:
        await event.message.edit_text(text, reply_markup=builder.as_markup(), parse_mode=ParseMode.MARKDOWN)

# --- ПРОФИЛЬ И АДМИНКА ---

@dp.message(Command("profile"))
@dp.callback_query(F.data == "profile")
async def cmd_profile(event: types.Message | types.CallbackQuery):
    user = event.from_user
    text = (
        f"👤 **твой профиль**\n\n"
        f"🆔 ID: `{user.id}`\n"
        f"🔗 Юзернейм: @{user.username if user.username else 'не указан'}\n"
        f"💰 Баланс: 0 звёзд\n\n"
        f"*для пополнения баланса используй кнопку покупки*"
    )
    if isinstance(event, types.CallbackQuery):
        await event.message.edit_text(text, reply_markup=get_main_menu(), parse_mode=ParseMode.MARKDOWN)
        await event.answer()
    else:
        await event.answer(text, reply_markup=get_main_menu(), parse_mode=ParseMode.MARKDOWN)

@dp.message(Command("addstars"))
async def cmd_addstars(message: types.Message):
    if message.from_user.id != config.ADMIN_ID:
        return
    try:
        amount = int(message.text.split()[1])
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("UPDATE stats SET total_stars = total_stars + ? WHERE id = 1", (amount,))
        conn.commit()
        conn.close()
        await message.answer(f"✅ Счётчик купленных звёзд увеличен на {amount}.")
    except:
        await message.answer("❌ Использование: /addstars 100")

# --- ЗАПУСК ---
async def main():
    print("Бот Aki Stars запущен...")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())