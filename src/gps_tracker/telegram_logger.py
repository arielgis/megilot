import requests
import logging
import time
from queue import Queue, Full, Empty
from threading import Thread


pending = Queue(maxsize=100)

logger = logging.getLogger(__name__)

MIN_INTERVAL = 180
HEARTBEAT_INTERVAL = 6 * 60 * 60
last_sent = {}


def send_location(bot_token, chat_id, device_id, lat, lon,
                   battery=None, speed=None):
    now = time.monotonic()

    if now - last_sent.get(device_id, -MIN_INTERVAL) < MIN_INTERVAL:
        return

    battery_str = f"{battery}%" if battery is not None else "N/A"
    speed_str = f"{speed:.1f} km/h" if speed is not None else "N/A"

    text = (
        f"📍 GPS Position: {device_id}\n"
        f"🔋 Battery: {battery_str}\n"
        f"🚗 Speed: {speed_str}\n"
        f"https://www.google.com/maps?q={lat:.6f},{lon:.6f}"
    )

    try:
        response = requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=5
        )
        response.raise_for_status()
        last_sent[device_id] = now
        logger.info(f"TELEGRAM | {device_id} | SENT")

    except requests.RequestException as e:
        logger.warning(
            f"TELEGRAM | {device_id} | FAILED | {type(e).__name__}"
        )

def submit(location):
    if not location["gps_valid"]:
        return

    try:
        pending.put_nowait(location.copy())
    except Full:
        logger.warning("TELEGRAM | Queue full")


def worker(bot_token, chat_id, devices):
    send_startup(bot_token, chat_id)
    last_heartbeat = time.monotonic()

    while True:
        now = time.monotonic()

        if now - last_heartbeat >= HEARTBEAT_INTERVAL:
            send_heartbeat(bot_token, chat_id)
            last_heartbeat = time.monotonic()

        try:
            location = pending.get(timeout=1)
        except Empty:
            continue

        try:
            device_id = devices.get(location["terminal_id"])

            if device_id is not None:
                send_location(
                    bot_token,
                    chat_id,
                    device_id,
                    location["latitude"],
                    location["longitude"],
                    location.get("battery"),
                    location.get("speed")
                )
        finally:
            pending.task_done()


def start(bot_token, chat_id, devices):
    Thread(
        target=worker,
        args=(bot_token, chat_id, devices),
        daemon=True
    ).start()


def send_startup(bot_token, chat_id):
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": "🟢 GPS Tracker - Code restarted."
            },
            timeout=5
        )
        response.raise_for_status()
        logger.info("TELEGRAM | Startup | SENT")

    except requests.RequestException as e:
        logger.warning(
            f"TELEGRAM | Startup | FAILED | {type(e).__name__}"
        )

def send_heartbeat(bot_token, chat_id):
    try:
        response = requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={
                "chat_id": chat_id,
                "text": "✅ GPS Server - Live and running."
            },
            timeout=5
        )
        response.raise_for_status()
        logger.info("TELEGRAM | Heartbeat | SENT")

    except requests.RequestException as e:
        logger.warning(
            f"TELEGRAM | Heartbeat | FAILED | {type(e).__name__}"
        )