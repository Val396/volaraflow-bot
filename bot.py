import asyncio
import time
import os
import requests
import sqlite3

from aiogram import Bot, Dispatcher, types

# =====================
# TOKEN
# =====================

TOKEN = os.getenv("TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()

COOLDOWN = 300  # 5 минут

# =====================
# DB
# =====================

conn = sqlite3.connect("alerts.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    symbol TEXT,
    target_price REAL,
    direction TEXT,
    last_notified REAL DEFAULT 0,
    active INTEGER DEFAULT 1
)
""")

conn.commit()

# =====================
# PRICE FROM BYBIT
# =====================

def get_price(symbol):
    url = f"https://api.bybit.com/v5/market/tickers?category=spot&symbol={symbol}"
    r = requests.get(url).json()
    return float(r["result"]["list"][0]["lastPrice"])

# =====================
# /alert command
# =====================

@dp.message()
async def handler(message: types.Message):
    text = message.text.lower()

    if text.startswith("/alert"):
        try:
            _, symbol, price, direction = text.split()

            cursor.execute("""
                INSERT INTO alerts (user_id, symbol, target_price, direction)
                VALUES (?, ?, ?, ?)
            """, (
                message.from_user.id,
                symbol.upper(),
                float(price),
                direction
            ))

            conn.commit()

            await message.answer(
                f"✅ Alert set:\n{symbol.upper()} {direction} {price}"
            )

        except:
            await message.answer("❌ Use: /alert BTCUSDT 70000 above")

# =====================
# CHECK LOOP
# =====================

async def check_alerts():
    while True:
        now = time.time()

        cursor.execute("SELECT * FROM alerts WHERE active = 1")
        alerts = cursor.fetchall()

        for a in alerts:
            (
                alert_id,
                user_id,
                symbol,
                target,
                direction,
                last_notif,
                active
            ) = a

            try:
                price = get_price(symbol)

                triggered = (
                    (direction == "above" and price >= target) or
                    (direction == "below" and price <= target)
                )

                if triggered and now - last_notif > COOLDOWN:
                    await bot.send_message(
                        user_id,
                        f"🚨 {symbol}: {price}\nTarget: {target}"
                    )

                    cursor.execute("""
                        UPDATE alerts
                        SET last_notified = ?
                        WHERE id = ?
                    """, (now, alert_id))

                    conn.commit()

            except Exception as e:
                print(e)

        await asyncio.sleep(10)

# =====================
# MAIN
# =====================

async def main():
    asyncio.create_task(check_alerts())
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())