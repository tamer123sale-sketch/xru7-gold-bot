
import os
import time
import threading
import requests
from decimal import Decimal
from flask import Flask

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
app = Flask(__name__)

@app.route("/")
def home():
    return "XRU7 GOLD BOT is running!"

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
                params={"timeout": 30, "offset": offset},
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

                if command == "/start":
                    reply = (
                        "مرحباً بك في XRU7 GOLD BOT\n\n"
                        "محاكي تعليمي لاستراتيجية 15 دقيقة.\n\n"
                        "/demo - تجربة الاستراتيجية\n"
                        "/status - حالة البوت\n"
                        "/help - المساعدة"
                    )

                elif command == "/help":
                    reply = (
                        "أوامر البوت:\n"
                        "/start - البداية\n"
                        "/demo - تجربة افتراضية\n"
                        "/status - حالة النظام\n\n"
                        "لا توجد صفقات حقيقية."
                    )

                elif command == "/status":
                    reply = (
                        "XRU7 GOLD BOT\n"
                        "الحالة: يعمل\n"
                        "الوضع: محاكاة تعليمية\n"
                        "البيانات: اصطناعية\n"
                        "مراقبة السوق الحقيقية: غير مفعلة"
                    )

                elif command == "/demo":
                    H = Decimal("2400")
                    L = Decimal("2390")
                    C = Decimal("2398")

                    R = H - L
                    BUY = C + R / Decimal(3)
                    SELL = C - R / Decimal(3)

                    # شمعة اختراق افتراضية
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
                            "شمعة الإعداد: افتراضية\n"
                            f"BUY level: {BUY:.2f}\n"
                            f"SELL level: {SELL:.2f}\n\n"
                            f"الإشارة: {direction}\n"
                            f"الإغلاق الافتراضي: {entry:.2f}\n"
                            f"TP الافتراضي: {tp:.2f}\n"
                            f"SL الافتراضي: {sl:.2f}\n\n"
                            "هذه تجربة تعليمية بأسعار مصطنعة، "
                            "وليست إشارة تداول حقيقية."
                        )
                    else:
                        reply = "لا يوجد اختراق في هذه التجربة."

                else:
                    reply = "اكتب /start لعرض أوامر البوت."

                requests.post(
                    url + "sendMessage",
                    json={"chat_id": chat_id, "text": reply},
                    timeout=15
                )

        except Exception as error:
            print("Connection error:", error)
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
