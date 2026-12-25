import socket
import os
import threading
from dotenv import load_dotenv
from datetime import datetime, timezone
from proxy import handle_proxy
from jt808 import (
    parse_header,
    validate_checksum,
    build_registration_response,
    build_general_response,
    extract_frames,
    unescape_frame,
    parse_location,
    MessageID,
    ResponseResult,
    HEADER_LENGTH,
    AUTH_TOKEN
)


load_dotenv()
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

def handle_client(conn, addr):
    print(f"Connected by {addr}")
    buffer = b""

    with conn:
        while True:
            data = conn.recv(4096)

            if not data:
                print(f"Disconnected: {addr}")
                break

            buffer += data
            frames, buffer = extract_frames(buffer)

            for frame in frames:
                process_message(conn, frame)

def process_message(conn, data):
    received_time = datetime.now(timezone.utc)
    print(f"\n[{received_time:%Y-%m-%d %H:%M:%S} UTC]")
    print(f"Received: {data}")
    print(f"HEX: {data.hex(' ')}")

    data = unescape_frame(data)

    if not validate_checksum(data):
        print("Invalid checksum")
        return

    header = parse_header(data)
    print(header)

    response = None

    if header["message_id"] == MessageID.REGISTRATION:
        response = build_registration_response(header, 1)

    elif header["message_id"] == MessageID.AUTHENTICATION:
        token = data[1 + HEADER_LENGTH:-2]
        result = (
            ResponseResult.SUCCESS
            if token == AUTH_TOKEN
            else ResponseResult.FAILURE
        )
        response = build_general_response(header, 2, result)

    elif header["message_id"] == MessageID.HEARTBEAT:
        response = build_general_response(header, 3)

    elif header["message_id"] == MessageID.LOCATION_REPORT:
        location = parse_location(data)
        
        gps_time = datetime.strptime(
            location["timestamp"], "%y%m%d%H%M%S"
        )

        print(
            f"Tracker: {header['terminal_id']} | "           
            f"GPS Time: {gps_time:%Y-%m-%d %H:%M:%S} | "
            f"GPS: {'VALID' if location['gps_valid'] else 'INVALID'} | "
            f"Lat: {location['latitude']:.6f} | "
            f"Lon: {location['longitude']:.6f} | "
            f"Speed: {location['speed']:.1f} km/h"
        )
        response = build_general_response(header, 3)

    if response is not None:
        conn.sendall(response)
        print(f"Sent: {response.hex(' ')}")


def accept_connections(server, port):
    remote_host, remote_port = UPSTREAMS[port]

    while True:
        conn, addr = server.accept()

        print(f"Connected by {addr} on port {port}")

        threading.Thread(
            target=handle_proxy,
            args=(conn, remote_host, remote_port),
            daemon=True
        ).start()


def run_server(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen()

        print(f"Listening on port {port}")

        accept_connections(server, port)


def main():
    threading.Thread(
        target=run_server,
        args=(HOST, PORT2),
        daemon=True
    ).start()

    run_server(HOST, PORT1)


if __name__ == "__main__":
    main()