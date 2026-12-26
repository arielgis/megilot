from dotenv import load_dotenv
import os
import requests

load_dotenv()

token = os.environ["TELEGRAM_LOGGER_BOT_TOKEN"]
chat_id = os.environ["TELEGRAM_CHAT_ID"]
response = requests.post(
    f"https://api.telegram.org/bot{token}/sendMessage",
    json={
        "chat_id": chat_id,
        "text": "🟢 GPS Tracker - Test message"
    },
    timeout=5
)

print(response.json())