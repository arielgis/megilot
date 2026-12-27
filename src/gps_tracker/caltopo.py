import logging
import requests
from queue import Queue, Full
from threading import Thread
from datetime import datetime, timezone
import time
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
            logger.warning(
                f"CALTOPO | {device_id} | SKIPPED | "
                f"OUT_OF_ORDER | "
                f"GPS_TIME={timestamp.isoformat()} | "
                f"LAST_SENT={last_sent[device_id].isoformat()}"
            )
            return

    params = {
        "id": device_id,
        "lat": location["latitude"],
        "lng": location["longitude"],
    }

    url = f"{BASE_URL}/{connect_key}"

    worker_start = datetime.now(timezone.utc)
    t0 = time.monotonic()

    try:
        response = requests.get(
            url,
            params=params,
            timeout=TIMEOUT
        )

        http_delay = time.monotonic() - t0
        worker_end = datetime.now(timezone.utc)

        logger.info(f"CALTOPO | HTTP: {response.status_code}")
        logger.info(f"CALTOPO | RESPONSE: {response.text}")

        response.raise_for_status()

        last_sent[device_id] = timestamp
        status = "SENT"

    except requests.RequestException as e:
        http_delay = time.monotonic() - t0
        worker_end = datetime.now(timezone.utc)

        status = "FAILED"
        logger.warning(
            f"CALTOPO | {device_id} | FAILED | "
            f"{type(e).__name__}"
        )

    upstream_delay = location["delay_seconds"]

    internal_delay = (
        worker_start - location["received_at"]
    ).total_seconds()

    total_delay = (
        worker_end - timestamp
    ).total_seconds()

    logger.info(
        f"CALTOPO | {device_id} | {status} | "
        f"GPS_TIME={timestamp.isoformat()} | "
        f"Upstream={upstream_delay:.3f}s | "
        f"Internal={internal_delay:.3f}s | "
        f"HTTP={http_delay:.3f}s | "
        f"Total={total_delay:.3f}s"
    )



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