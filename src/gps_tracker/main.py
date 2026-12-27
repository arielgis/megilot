import socket
import os
import threading
from dotenv import load_dotenv
from proxy import handle_proxy
import jt808
import h02
import logging
import time
import caltopo
import telegram_logger
from decoder import Decoder

logging.Formatter.converter = time.gmtime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)

load_dotenv()
CALTOPO_CONNECT_KEY = os.environ["CALTOPO_CONNECT_KEY"]
TELEGRAM_TOKEN = os.environ["TELEGRAM_LOGGER_BOT_TOKEN"]
TELEGRAM_CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
CALTOPO_DEVICES = {
    key.removeprefix("CALTOPO_DEVICE_"): value
    for key, value in os.environ.items()
    if key.startswith("CALTOPO_DEVICE_")
}
logger.info(f"CalTopo devices: {CALTOPO_DEVICES}")
HOST = os.getenv("HOST")
PORT1 = int(os.getenv("PORT1"))
PORT2 = int(os.getenv("PORT2"))
UPSTREAMS = {
    PORT1: (
        os.environ["PORT1_REMOTE_HOST"],
        int(os.environ["PORT1_REMOTE_PORT"])
    ),
    PORT2: (
        os.environ["PORT2_REMOTE_HOST"],
        int(os.environ["PORT2_REMOTE_PORT"])
    )
}
PROTOCOLS = {
    PORT1: jt808,
    PORT2: h02
}

def accept_connections(server, port):
    remote_host, remote_port = UPSTREAMS[port]
    protocol = PROTOCOLS[port]

    while True:
        conn, addr = server.accept()

        logger.info(f"Connected by {addr} on port {port}")

        decoder = Decoder(protocol, port)

        threading.Thread(
            target=handle_proxy,
            args=(
                conn,
                remote_host,
                remote_port,
                decoder.feed
            ),
            daemon=True
        ).start()


def run_server(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen()

        logger.info(f"Listening on port {port}")

        accept_connections(server, port)


def main():
    caltopo.start(CALTOPO_CONNECT_KEY, CALTOPO_DEVICES)

    telegram_logger.start(
        TELEGRAM_TOKEN,
        TELEGRAM_CHAT_ID,
        CALTOPO_DEVICES
    )

    threading.Thread(
        target=run_server,
        args=(HOST, PORT2),
        daemon=True
    ).start()

    run_server(HOST, PORT1)


if __name__ == "__main__":
    main()