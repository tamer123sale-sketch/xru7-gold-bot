
import os
import time
import threading
import logging
from decimal import Decimal, InvalidOperation

import requests
from flask import Flask, jsonify

# =========================
# SETTINGS
# =========================

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GOLDPRICE_API_KEY = os.getenv("GOLDPRICE_API_KEY")

TELEGRAM_API = (
    f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
    if TELEGRAM_BOT_TOKEN else None
)

GOLD_API_URL = "https://api.goldprice.dev/v1/prices"

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

last_update_id = 0


# =========================
# GOLD PRICE
# =========================

def get_gold_price():
    if not GOLDPRICE_API_KEY:
        return None

    try:
        response = requests.get(
            GOLD_API_URL,
            params={"symbol": "XAU-USD-SPOT"},
            headers={
                "Authorization": f"Bearer {GOLDPRICE_API_KEY}"
            },
            timeout=15
        )

        response.raise_for_status()
        data = response.json()

        symbols = data.get("symbols", [])

        if isinstance(symbols, list) and symbols:
            item = symbols[0]
            return item.get("price") or item.get("ask")

        if isinstance(symbols, dict):
            item = symbols.get("XAU-USD-SPOT", {})
            if isinstance(item, dict):
                return item.get("price") or item.get("ask")

        return data.get("price")

    except Exception as e:
        logging.error("Gold price error: %s", e)
        return None


def format_price(price):
    try:
        return f"${float(price):,.2f}"
    except (ValueError, TypeError):
        return "غير متاح"


# =========================
# STRATEGY CALCULATOR
# =========================

def analyze_strategy(high, low, close, breakout_close):

    high = Decimal(str(high))
    low = Decimal(str(low))
    close = Decimal(str(close))
    breakout_close = Decimal(str(breakout_close))

    if high <= low:
        raise ValueError("High must be greater than Low")

    R = high - low

    buy_level = close + (R / Decimal("3"))
    sell_level = close - (R / Decimal("3"))

    result = {
        "R": R,
        "buy_level": buy_level,
        "sell_level": sell_level,
        "direction": "WAIT"
    }

    if breakout_close > buy_level:

        result.update({
            "direction": "BUY",
            "entry": breakout_close,
            "tp": breakout_close + R,
            "sl": breakout_close - (R / Decimal("2"))
        })

    elif breakout_close < sell_level:

        result.update({
            "direction": "SELL",
            "entry": breakout_close,
            "tp": breakout_close - R,
            "sl": breakout_close + (R / Decimal("2"))
        })

    return result


# =========================
# TELEGRAM
# =========================

def send_message(chat_id, text):

    if not TELEGRAM_API:
        return

    try:
        requests.post(
            f"{TELEGRAM_API}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": text
            },
            timeout=15
        )

    except Exception as e:
        logging.error("Telegram send error: %s", e)


def telegram_bot():

    global last_update_id

    if not TELEGRAM_API:
        logging.error("TELEGRAM_BOT_TOKEN is missing")
        return

    logging.info("Telegram bot started")

    while True:

        try:
            response = requests.get(
                f"{TELEGRAM_API}/getUpdates",
                params={
                    "offset": last_update_id + 1,
                    "timeout": 25
                },
                timeout=35
            )

            data = response.json()

            if not data.get("ok"):
                time.sleep(3)
                continue

            for update in data.get("result", []):

                last_update_id = update["update_id"]

                message = update.get("message", {})
                chat = message.get("chat", {})
                chat_id = chat.get("id")
                text = message.get("text", "")

                if not chat_id or not text:
                    continue

                parts = text.strip().split()
                command = parts[0].split("@")[0].lower()

                # START
                if command == "/start":

                    reply = (
                        "مرحبًا بك في XRU7 GOLD BOT\n\n"
                        "الأوامر المتاحة:\n"
                        "/start\n"
                        "/help\n"
                        "/status\n"
                        "/price\n"
                        "/demo\n"
                    )

                    send_message(chat_id, reply)

                # HELP
                elif command == "/help":

                    reply = (
                        "XRU7 GOLD BOT - HELP\n"
                        "----------------------\n"
                        "/start - بدء البوت\n"
                        "/help - المساعدة\n"
                        "/status - حالة النظام\n"
                        "/price - سعر الذهب\n\n"
                        "المحاكاة:\n"
                        "/demo HIGH LOW CLOSE BREAKOUT_CLOSE\n\n"
                        "مثال:\n"
                        "/demo 2400 2390 2395 2400"
                    )

                    send_message(chat_id, reply)

                # STATUS
                elif command == "/status":

                    reply = (
                        "XRU7 GOLD BOT\n"
                        "----------------------\n"
                        "الحالة: يعمل\n"
                        "الوضع: متابعة تعليمية\n"
                        f"مفتاح GoldPrice: "
                        f"{'موجود' if GOLDPRICE_API_KEY else 'غير موجود'}\n"
                        "سعر الذهب: عبر /price\n"
                        "محاكاة الاستراتيجية: متاحة عبر /demo\n"
                        "بيانات OHLC الحقيقية: غير مربوطة\n"
                        "مراقبة شموع 15 دقيقة: غير مفعلة\n"
                        "تنفيذ صفقات: غير متاح\n"
                    )

                    send_message(chat_id, reply)

                # PRICE
                elif command == "/price":

                    price = get_gold_price()

                    if price is None:
                        reply = "تعذر الحصول على سعر الذهب حاليًا."
                    else:
                        reply = (
                            "سعر الذهب XAU/USD\n"
                            f"{format_price(price)}\n\n"
                            "قد يتأخر السعر حسب الخطة والمصدر."
                        )

                    send_message(chat_id, reply)

                # DEMO
                elif command == "/demo":

                    if len(parts) != 5:

                        reply = (
                            "طريقة الاستخدام:\n"
                            "/demo HIGH LOW CLOSE BREAKOUT_CLOSE\n\n"
                            "مثال:\n"
                            "/demo 2400 2390 2395 2400"
                        )

                    else:

                        try:

                            result = analyze_strategy(
                                parts[1],
                                parts[2],
                                parts[3],
                                parts[4]
                            )

                            reply = (
                                "XRU7 STRATEGY DEMO\n"
                                "----------------------\n"
                                f"R: ${result['R']:.2f}\n"
                                f"BUY LEVEL: "
                                f"${result['buy_level']:.2f}\n"
                                f"SELL LEVEL: "
                                f"${result['sell_level']:.2f}\n\n"
                            )

                            if result["direction"] == "WAIT":

                                reply += (
                                    "الحالة: WAIT\n"
                                    "لم يحدث تجاوز للمستويات."
                                )

                            else:

                                reply += (
                                    f"الاتجاه الافتراضي: "
                                    f"{result['direction']}\n"
                                    f"سعر الاختبار: "
                                    f"${result['entry']:.2f}\n"
                                    f"TP: ${result['tp']:.2f}\n"
                                    f"SL: ${result['sl']:.2f}\n"
                                )

                            reply += (
                                "\nمحاكاة تعليمية فقط، "
                                "وليست توصية تداول."
                            )

                        except (ValueError, InvalidOperation):
                            reply = "خطأ: تأكد من إدخال أرقام صحيحة."

                        except Exception as e:
                            logging.error("Demo error: %s", e)
                            reply = "حدث خطأ أثناء المحاكاة."

                    send_message(chat_id, reply)

                else:

                    send_message(
                        chat_id,
                        "أمر غير معروف. أرسل /help"
                    )

        except Exception as e:

            logging.error("Telegram polling error: %s", e)
            time.sleep(5)


# =========================
# FLASK ROUTES
# =========================

@app.route("/")
def home():

    return jsonify({
        "name": "XRU7 GOLD BOT",
        "status": "running",
        "mode": "educational simulation",
        "strategy_demo": True,
        "real_ohlc": False,
        "automatic_15m_monitoring": False,
        "trade_execution": False
    })


@app.route("/health")
def health():

    return jsonify({
        "status": "ok"
    })


# =========================
# START
# =========================

if __name__ == "__main__":

    bot_thread = threading.Thread(
        target=telegram_bot,
        daemon=True
    )

    bot_thread.start()

    port = int(os.getenv("PORT", 10000))

    app.run(
        host="0.0.0.0",
        port=port
    )
