
import os
import time
import threading
import requests
from decimal import Decimal, InvalidOperation
from datetime import datetime
from flask import Flask

# إعدادات النظام
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GOLD_API_KEY = os.getenv("GOLDPRICE_API_KEY")

app = Flask(__name__)

GOLD_URL = "https://api.goldprice.dev/v1/spot/XAU-USD-SPOT"

# تخزين مؤقت لتقليل استهلاك طلبات API
price_cache = {
    "data": None,
    "time": 0
}

CACHE_SECONDS = 60


@app.route("/")
def home():
    return "XRU7 GOLD BOT is running!"


def get_gold_price():
    """جلب سعر الذهب من GoldPrice."""

    if not GOLD_API_KEY:
        raise Exception("مفتاح GOLDPRICE_API_KEY غير موجود في Render.")

    # استخدام آخر نتيجة ناجحة لمدة 60 ثانية
    if (
        price_cache["data"] is not None
        and time.time() - price_cache["time"] < CACHE_SECONDS
    ):
        return price_cache["data"]

    response = requests.get(
        GOLD_URL,
        headers={
            "Authorization": f"Bearer {GOLD_API_KEY}"
        },
        timeout=15
    )

    if response.status_code == 401:
        raise Exception("مفتاح API غير صالح.")

    if response.status_code == 429:
        raise Exception("تم بلوغ حد الطلبات. حاول لاحقًا.")

    response.raise_for_status()

    data = response.json()

    # التحقق من البيانات الأساسية
    if "price" not in data or "computed_at" not in data:
        raise Exception("استجابة API غير مكتملة.")

    price = Decimal(str(data["price"]))

    if price <= 0:
        raise Exception("السعر المستلم غير صالح.")

    result = {
        "price": price,
        "computed_at": data["computed_at"],
        "is_stale": bool(data.get("is_stale", False)),
        "symbol": data.get("symbol", "XAU"),
        "currency": data.get("quote_currency", "USD")
    }

    price_cache["data"] = result
    price_cache["time"] = time.time()

    return result


def format_price():
    """تنسيق رسالة السعر."""

    data = get_gold_price()

    try:
        date_value = datetime.fromisoformat(
            data["computed_at"].replace("Z", "+00:00")
        )
        formatted_date = date_value.strftime("%Y-%m-%d %H:%M UTC")
    except ValueError:
        formatted_date = data["computed_at"]

    if data["is_stale"]:
        freshness = "تحذير: المصدر يصف البيانات بأنها قديمة."
    else:
        freshness = "حالة المصدر: غير معلّمة بأنها قديمة."

    return (
        "XRU7 GOLD BOT\n"
        "--------------------\n"
        f"السعر: ${data['price']}\n"
        "الرمز: XAU/USD\n"
        "الوحدة: أونصة ذهبية (Troy Ounce)\n"
        f"وقت احتساب السعر: {formatted_date}\n"
        "تأخير الخطة المجانية: 15 دقيقة\n"
        f"{freshness}\n\n"
        "هذه بيانات متابعة تعليمية، "
        "وليست توصية أو إشارة تداول."
    )


def telegram_bot():
    if not TOKEN:
        print("TELEGRAM_BOT_TOKEN is missing")
        return

    url = f"https://api.telegram.org/bot{TOKEN}/"
    offset = None

    while True:
        try:
            response = requests.get(
                url + "getUpdates",
                params={
                    "timeout": 30,
                    "offset": offset
                },
                timeout=35
            )

            response.raise_for_status()
            data = response.json()

            for update in data.get("result", []):
                offset = update["update_id"] + 1

                message = update.get("message", {})
                chat_id = message.get("chat", {}).get("id")
                command = message.get("text", "").strip()

                if not chat_id:
                    continue

                command = command.split("@")[0].split()[0]

                if command == "/start":
                    reply = (
                        "مرحبًا بك في XRU7 GOLD BOT\n\n"
                        "متابعة تعليمية لأسعار الذهب.\n\n"
                        "/price - سعر الذهب\n"
                        "/status - حالة البوت\n"
                        "/demo - تجربة اصطناعية\n"
                        "/help - المساعدة"
                    )

                elif command == "/help":
                    reply = (
                        "أوامر XRU7 GOLD BOT:\n\n"
                        "/start - البداية\n"
                        "/price - جلب سعر الذهب\n"
                        "/status - حالة النظام\n"
                        "/demo - تجربة افتراضية\n\n"
                        "البيانات المجانية متأخرة 15 دقيقة."
                    )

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

                elif command == "/price":
                    try:
                        reply = format_price()
                    except requests.exceptions.Timeout:
                        reply = "انتهت مهلة الاتصال بمصدر الأسعار. حاول لاحقًا."
                    except requests.exceptions.RequestException:
                        reply = "تعذر الاتصال بمصدر أسعار الذهب."
                    except Exception as error:
                        print("Gold API error:", error)
                        reply = "تعذر جلب السعر. تحقق من إعدادات API في Render."

                elif command == "/demo":
                    H = Decimal("2400")
                    L = Decimal("2390")
                    C = Decimal("2398")

                    R = H - L
                    BUY = C + R / Decimal(3)
                    SELL = C - R / Decimal(3)

                    breakout_close = Decimal("2402")

                    if breakout_close > BUY:
                        direction = "BUY (افتراضي)"
                        entry = breakout_close
                        tp = entry + R
                        sl = entry - R / Decimal(2)

                    elif breakout_close < SELL:
                        direction = "SELL (افتراضي)"
                        entry = breakout_close
                        tp = entry - R
                        sl = entry + R / Decimal(2)

                    else:
                        direction = None

                    if direction:
                        reply = (
                            "XRU7 GOLD - DEMO\n"
                            "------------------\n"
                            "شمعة الإعداد: اصطناعية\n"
                            f"BUY level: {BUY:.2f}\n"
                            f"SELL level: {SELL:.2f}\n"
                            f"الإشارة الافتراضية: {direction}\n"
                            f"الإغلاق الافتراضي: {entry:.2f}\n"
                            f"TP الافتراضي: {tp:.2f}\n"
                            f"SL الافتراضي: {sl:.2f}\n\n"
                            "هذه تجربة حسابية فقط، "
                            "وليست إشارة تداول حقيقية."
                        )
                    else:
                        reply = "لا يوجد اختراق في هذه التجربة."

                else:
                    reply = "اكتب /start لعرض أوامر البوت."

                requests.post(
                    url + "sendMessage",
                    json={
                        "chat_id": chat_id,
                        "text": reply
                    },
                    timeout=15
                )

        except Exception as error:
            print("Telegram connection error:", error)
            time.sleep(5)


if __name__ == "__main__":
    threading.Thread(
        target=telegram_bot,
        daemon=True
    ).start()

    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 10000))
    )
