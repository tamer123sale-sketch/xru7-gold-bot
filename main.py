
import os
import time
import threading
import logging
import requests

from decimal import Decimal, InvalidOperation
from datetime import datetime
from flask import Flask

# ==============================
# XRU7 GOLD BOT
# ==============================

logging.basicConfig(level=logging.INFO)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GOLD_API_KEY = os.getenv("GOLDPRICE_API_KEY")

GOLD_URL = "https://api.goldprice.dev/v1/prices"

CACHE_SECONDS = 60

app = Flask(__name__)

price_cache = {
    "data": None,
    "time": 0
}

session = requests.Session()


# ==============================
# الصفحة الرئيسية
# ==============================

@app.route("/")
def home():
    return "XRU7 GOLD BOT is running!"


@app.route("/health")
def health():
    return {
        "status": "running",
        "mode": "educational"
    }


# ==============================
# جلب سعر الذهب
# ==============================

def get_gold_price():

    if not GOLD_API_KEY:
        raise Exception("GOLDPRICE_API_KEY missing")

    if (
        price_cache["data"] is not None
        and time.time() - price_cache["time"] < CACHE_SECONDS
    ):
        return price_cache["data"]

    response = session.get(
        GOLD_URL,
        params={"symbol": "XAU-USD-SPOT"},
        headers={
            "Authorization": f"Bearer {GOLD_API_KEY}",
            "Accept": "application/json"
        },
        timeout=20
    )

    if response.status_code == 401:
        raise Exception("API key unauthorized")

    if response.status_code == 403:
        raise Exception("API access forbidden")

    if response.status_code == 429:
        raise Exception("API rate limit reached")

    response.raise_for_status()

    data = response.json()

    # قراءة بيانات الذهب
    symbols = data.get("symbols", [])

    if not symbols:
        raise Exception("No symbols in API response")

    gold = next(
        (
            item for item in symbols
            if item.get("symbol") == "XAU-USD-SPOT"
        ),
        symbols[0]
    )

    if "price" not in gold:
        raise Exception("Price field missing")

    try:
        price = Decimal(str(gold["price"]))
    except (InvalidOperation, TypeError):
        raise Exception("Invalid price value")

    if not price.is_finite() or price <= 0:
        raise Exception("Invalid gold price")

    result = {
        "price": price,
        "computed_at": gold.get(
            "computed_at",
            data.get("computed_at", "غير متوفر")
        ),
        "is_stale": gold.get("is_stale", data.get("is_stale", False)),
        "symbol": gold.get("symbol", "XAU-USD-SPOT"),
        "currency": gold.get("quote_currency", "USD"),
        "unit": gold.get("unit", "Troy Ounce"),
        "delayed_minutes": gold.get(
            "delayed_minutes",
            data.get("delayed_minutes", 15)
        )
    }

    price_cache["data"] = result
    price_cache["time"] = time.time()

    return result


# ==============================
# تنسيق السعر
# ==============================

def format_price():

    data = get_gold_price()

    timestamp = data["computed_at"]

    try:
        date_value = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

        formatted_date = date_value.strftime(
            "%Y-%m-%d %H:%M UTC"
        )

    except (ValueError, AttributeError):
        formatted_date = str(timestamp)

    freshness = (
        "تحذير: البيانات قديمة حسب المصدر."
        if data["is_stale"]
        else "المصدر لم يعلّم البيانات بأنها قديمة."
    )

    return (
        "XRU7 GOLD BOT\n"
        "----------------------\n"
        f"سعر الذهب: ${data['price']}\n"
        "الرمز: XAU/USD\n"
        f"الوحدة: {data['unit']}\n"
        f"وقت احتساب السعر: {formatted_date}\n"
        f"التأخير المعلن: {data['delayed_minutes']} دقيقة\n"
        f"{freshness}\n\n"
        "المصدر: GoldPrice API\n"
        "الوضع: متابعة تعليمية فقط."
    )


# ==============================
# إرسال رسالة تيليجرام
# ==============================

def send_message(chat_id, message):

    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"

    response = session.post(
        url,
        json={
            "chat_id": chat_id,
            "text": message
        },
        timeout=20
    )

    response.raise_for_status()


# ==============================
# تشغيل بوت تيليجرام
# ==============================

def telegram_bot():

    if not TOKEN:
        logging.error("TELEGRAM_BOT_TOKEN is missing")
        return

    url = f"https://api.telegram.org/bot{TOKEN}/"
    offset = None

    while True:

        try:
            response = session.get(
                url + "getUpdates",
                params={
                    "timeout": 30,
                    "offset": offset
                },
                timeout=40
            )

            response.raise_for_status()
            updates = response.json()

            if not updates.get("ok"):
                raise Exception("Telegram API returned an error")

            for update in updates.get("result", []):

                offset = update["update_id"] + 1

                message = update.get("message", {})
                chat_id = message.get("chat", {}).get("id")

                command_text = message.get("text", "").strip()

                if not chat_id or not command_text:
                    continue

                command_parts = command_text.split()
                command = command_parts[0].split("@")[0].lower()

                # /start
                if command == "/start":

                    reply = (
                        "مرحبًا بك في XRU7 GOLD BOT\n\n"
                        "بوت متابعة تعليمية لأسعار الذهب.\n\n"
                        "/price - سعر الذهب\n"
                        "/status - حالة البوت\n"
                        "/help - المساعدة"
                    )

                # /help
                elif command == "/help":

                    reply = (
                        "أوامر XRU7 GOLD BOT:\n\n"
                        "/start - البداية\n"
                        "/price - سعر الذهب\n"
                        "/status - حالة النظام\n"
                        "/help - المساعدة\n\n"
                        "ملاحظة: بيانات الخطة المجانية قد تكون متأخرة."
                    )

                # /status
                elif command == "/status":

                    api_status = (
                        "مفتاح GoldPrice: موجود"
                        if GOLD_API_KEY
                        else "مفتاح GoldPrice: غير موجود"
                    )

                    reply = (
                        "XRU7 GOLD BOT\n"
                        "الحالة: يعمل\n"
                        "الوضع: متابعة تعليمية\n"
                        f"{api_status}\n"
                        "مراقبة شموع 15 دقيقة: غير مفعلة\n"
                        "تنفيذ صفقات: غير متاح"
                    )

                # /price
                elif command == "/price":

                    try:
                        reply = format_price()

                    except requests.exceptions.Timeout:
                        logging.exception("Gold API timeout")
                        reply = "انتهت مهلة الاتصال بمصدر الأسعار."

                    except requests.exceptions.HTTPError as error:
                        logging.error("Gold API HTTP error: %s", error)
                        reply = "رفض مصدر الأسعار الطلب. تحقق من المفتاح والصلاحيات."

                    except requests.exceptions.RequestException:
                        logging.exception("Gold API connection error")
                        reply = "تعذر الاتصال بمصدر أسعار الذهب."

                    except Exception as error:
                        logging.error("Gold API error: %s", error)
                        reply = "تعذر جلب السعر. راجع سجلات Render."

                else:

                    reply = "اكتب /start لعرض الأوامر."

                try:
                    send_message(chat_id, reply)

                except Exception:
                    logging.exception("Telegram sendMessage failed")

        except Exception:
            logging.exception("Telegram polling error")
            time.sleep(5)


# ==============================
# تشغيل التطبيق
# ==============================

if __name__ == "__main__":

    threading.Thread(
        target=telegram_bot,
        daemon=True
    ).start()

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 10000))
    )
