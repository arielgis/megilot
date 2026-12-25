import logging
import requests
from queue import Queue, Full
from threading import Thread

logger = logging.getLogger(__name__)

BASE_URL = "https://caltopo.com/api/v1/position/report"
TIMEOUT = 5

pending = Queue(maxsize=100)
last_sent = {}


def send_location(location, connect_key, devices):
    terminal_id = location["terminal_id"]
    device_id = devices.get(terminal_id)

    if device_id is None:
        logger.warning(f"Unregistered device: {terminal_id}")
        return

    timestamp = location["timestamp"]

    if device_id in last_sent:
        if timestamp <= last_sent[device_id]:
            return

    params = {
        "id": device_id,
        "lat": location["latitude"],
        "lng": location["longitude"],
    }

    url = f"{BASE_URL}/{connect_key}"

    try:
        response = requests.get(
            url,
            params=params,
            timeout=TIMEOUT
        )

        logger.info(f"CALTOPO | URL: {response.url}")
        logger.info(f"CALTOPO | HTTP: {response.status_code}")
        logger.info(f"CALTOPO | RESPONSE: {response.text}")

        response.raise_for_status()

        last_sent[device_id] = timestamp

        logger.info(f"CALTOPO | {device_id} | SENT")

    except requests.RequestException as e:
        logger.warning(f"CALTOPO | {device_id} | FAILED | {e}")


def submit(location):
    if not location["gps_valid"]:
        return

    try:
        pending.put_nowait(location.copy())
    except Full:
        logger.warning("CALTOPO | Queue full")


def worker(connect_key, devices):
    while True:
        location = pending.get()

        try:
            send_location(location, connect_key, devices)
        finally:
            pending.task_done()


def start(connect_key, devices):
    Thread(
        target=worker,
        args=(connect_key, devices),
        daemon=True
    ).start()