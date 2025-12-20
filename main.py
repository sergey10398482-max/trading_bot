import asyncio
import logging
import os
from aiohttp import web
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

# --- СЕРВЕР ДЛЯ RENDER ---
async def handle(request):
    return web.Response(text="Bot is running")

app = web.Application()
app.router.add_get('/', handle)

# ==========================================================
API_TOKEN = '7967867238:AAHkAQQgZCSETr96tqAciLZCkMUM1pw7MaA' # ПРОВЕРЬ ТОКЕН ПЕРЕД ВСТАВКОЙ
# ==========================================================

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Лимиты плеч
EXCHANGE_LIMITS = {
    "Binance": {"BTC": 125, "ETH": 100, "default": 50},
    "MEXC": {"BTC": 500, "ETH": 200, "default": 100},
    "Bybit": {"BTC": 100, "ETH": 100, "default": 50},
    "OKX": {"BTC": 100, "ETH": 100, "default": 50},
    "BingX": {"BTC": 150, "ETH": 100, "default": 50},
}

class TradeBot(StatesGroup):
    deposit, risk, asset, exchange, side, entry, tp, sl = [State() for _ in range(8)]

def get_exchange_kb():
    ex = list(EXCHANGE_LIMITS.keys()) + ["Bitget", "KuCoin", "Gate.io", "WhiteBit"]
    buttons = [ex[i:i + 3] for i in range(0, len(ex), 3)]
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=n) for n in r] for r in buttons], resize_keyboard=True)

def get_side_kb():
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text="Long 🟢"), KeyboardButton(text="Short 🔴")]], resize_keyboard=True)

# 1) ПРАВИЛА
@dp.message(Command("rules"))
async def show_rules(message: types.Message):
    rules = (
        "📜 **ПРАВИЛА ИСПОЛЬЗОВАНИЯ БОТА**\n\n"
        "1. На вопросы бота про депозит или процент, ответ должен следовать просто числом, целым или десятичным не важно, главное без значков процента или доллара.\n"
        "2. Бот не создан для торговли вместо вас, бот это не фин. рекомендация, а просто калькулятор маржи и плеч в сделке под ваши требования и депозит.\n"
        "3. Если нашли ошибку в боте, хотите предложить правки или какие-то нововведения в бота пишите в тг @Nic0rn"
    )
    await message.answer(rules, parse_mode="Markdown")

# 2) СТАРТ
@dp.message(Command("start"))
async def start(m, state: FSMContext):
    await state.clear()
    await m.answer("Приветствую. Я - калькулятор для трейдинга и я помогу тебе рассчитывать маржу и плечи в твои сделки. Первый вопрос - какой у тебя депозит (чем точнее укажешь тем точнее будут расчеты)?")
    await state.set_state(TradeBot.deposit)

# 3) ОБРАБОТКА ВВОДА ЦИФР (ОШИБКИ)
async def validate_float(m: types.Message):
    try:
        val = m.text.replace(',', '.').replace('%', '').replace('$', '')
        return float(val)
    except:
        return None

# 4) РИСК
@dp.message(TradeBot.deposit)
async def step1(m, state):
    val = await validate_float(m)
    if val is None: return await m.answer("Ошибка! Введи только число без лишних знаков ($).")
    await state.update_data(deposit=val)
    await m.answer("Отлично, идем дальше. Какой % от депозита ты готов терять в случае неудачной сделки? (число вводи без процента иначе бот не увидит твой ответ)")
    await state.set_state(TradeBot.risk)

# 5) АКТИВ
@dp.message(TradeBot.risk)
async def step2(m, state):
    val = await validate_float(m)
    if val is None: return await m.answer("Ошибка! Введи числовое значение процента риска.")
    await state.update_data(risk=val)
    await m.answer("Отлично, теперь определимся с тем, что ты будешь торговать. Какой актив выберем? (пример BTC/USDT ИМЕННО ВОТ ТАК КАК В ПРИМЕРЕ !!!)")
    await state.set_state(TradeBot.asset)

# 6) БИРЖА
@dp.message(TradeBot.asset)
async def step3(m, state):
    await state.update_data(asset=m.text.upper())
    await m.answer("Отлично. Теперь определимся с какой биржей мы будем работать. На какой бирже ты торгуешь? (это нужно для того чтобы бот понимал ограничения по плечу в сделке)", reply_markup=get_exchange_kb())
    await state.set_state(TradeBot.exchange)

# 7) НАПРАВЛЕНИЕ
@dp.message(TradeBot.exchange)
async def step4(m, state):
    await state.update_data(exchange=m.text)
    await m.answer("Отлично. Определимся с направлением в сделке. Куда будем торговать?", reply_markup=get_side_kb())
    await state.set_state(TradeBot.side)

# 8) ЦЕНА ВХОДА
@dp.message(TradeBot.side)
async def step5(m, state):
    await state.update_data(side=m.text)
    await m.answer("Отлично. По какой цене будем заходить в сделку? (ответ должен быть без знака доллар и так далее, только цена !!!)", reply_markup=ReplyKeyboardRemove())
    await state.set_state(TradeBot.entry)

# 9) ТЕЙК
@dp.message(TradeBot.entry)
async def step6(m, state):
    val = await validate_float(m)
    if val is None: return await m.answer("Ошибка! Введите цену входа числом.")
    await state.update_data(entry=val)
    await m.answer("Отлично. Теперь определимся с ценой Take Profit (без знаков доллар и т.д, только цена)")
    await state.set_state(TradeBot.tp)

# 10) СТОП
@dp.message(TradeBot.tp)
async def step7(m, state):
    val = await validate_float(m)
    if val is None: return await m.answer("Ошибка! Введите цену тейка числом.")
    await state.update_data(tp=val)
    await m.answer("Отлично, теперь определимся с ценой Stop Loss")
    await state.set_state(TradeBot.sl)

# 11) ФИНАЛ
@dp.message(TradeBot.sl)
async def finish(m, state):
    val = await validate_float(m)
    if val is None: return await m.answer("Ошибка! Введите цену стопа числом.")
    
    data = await state.get_data()
    sl_price = val
    entry = data['entry']
    asset = data['asset']
    exchange = data['exchange']
    
    risk_money = data['deposit'] * (data['risk'] / 100)
    stop_dist = abs(entry - sl_price) / entry
    
    if stop_dist == 0: 
        return await m.answer("Ошибка! Цена входа не может быть равна стопу. Нажми /start")

    required_volume = risk_money / stop_dist
    ex_data = EXCHANGE_LIMITS.get(exchange, {"default": 50})
    max_lev = ex_data.get(asset.split('/')[0], ex_data.get("default", 50))

    # Логика приоритета маржи
    ideal_margin = risk_money
    needed_lev = required_volume / ideal_margin

    if needed_lev > max_lev:
        final_lev = float(max_lev)
        final_margin = required_volume / final_lev
    elif needed_lev < 2:
        final_lev = 2.0
        final_margin = required_volume / final_lev
    else:
        final_lev = needed_lev
        final_margin = ideal_margin

    if final_margin > data['deposit']:
        return await m.answer("Ошибка: Даже с макс. плечом не хватает депозита для такого риска. Попробуйте увеличить стоп или уменьшить риск.")

    res = (
        f"Ты справился со всеми вопросами, молодец ! вот твои значения:\n\n"
        f"⚙️ **Плечо: x{round(final_lev, 1)}**\n"
        f"💰 **Маржа в сделку: {final_margin:.2f} $**\n\n"
        f"Если найдешь еще торговых ситуаций - всегда буду рад помочь с подсчетами !!!"
    )
    await m.answer(res, parse_mode="Markdown")
    await state.clear()

async def run_all():
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', int(os.getenv("PORT", 10000)))
    await site.start()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(run_all())

