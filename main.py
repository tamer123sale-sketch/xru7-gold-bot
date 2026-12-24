import os
import time
import threading
import requests
from flask import Flask

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
app = Flask(__name__)

@app.route("/")
def home():
    return "XRU7 GOLD BOT is running!"

def telegram_bot():
    if not TOKEN:
        print("لم يتم ضبط TELEGRAM_BOT_TOKEN")
        return

    url = f"https://api.telegram.org/bot{TOKEN}/"

    offset = None

    while True:
        try:
            response = requests.get(
                url + "getUpdates",
                params={"timeout": 30, "offset": offset},
                timeout=35
            ).json()

            for update in response.get("result", []):
                offset = update["update_id"] + 1

                message = update.get("message", {})
                chat_id = message.get("chat", {}).get("id")
                text = message.get("text", "")

                if not chat_id:
                    continue

                if text == "/start":
                    reply = (
                        "مرحباً بك في XRU7 GOLD BOT\n\n"
                        "البوت يعمل بنظام المحاكاة التعليمية.\n"
                        "لا ينفذ صفقات حقيقية."
                    )
                elif text == "/help":
                    reply = "البوت قيد التطوير."
                else:
                    reply = "اكتب /start للبدء."

                requests.post(
                    url + "sendMessage",
                    json={"chat_id": chat_id, "text": reply},
                    timeout=15
                )

        except Exception as error:
            print("Connection error:", error)
            time.sleep(5)

if __name__ == "__main__":
    threading.Thread(target=telegram_bot, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 10000)))
