import socket
import os
import threading
from dotenv import load_dotenv
from jt808 import (
    parse_header,
    validate_checksum,
    build_registration_response,
    build_general_response,
    extract_frames,
    unescape_frame,
    parse_location,
    AUTH_TOKEN
)

load_dotenv()
HOST = os.getenv("HOST")
PORT1 = int(os.getenv("PORT1"))
PORT2 = int(os.getenv("PORT2"))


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
    print(f"Received: {data}")
    print(f"HEX: {data.hex(' ')}")

    data = unescape_frame(data)

    if not validate_checksum(data):
        print("Invalid checksum")
        return

    header = parse_header(data)
    print(header)

    response = None

    if header["message_id"] == 0x0100:
        response = build_registration_response(header, 1)

    elif header["message_id"] == 0x0102:
        token = data[13:-2]
        result = 0 if token == AUTH_TOKEN else 1
        response = build_general_response(header, 2, result)

    elif header["message_id"] in (0x0002, 0x0200):
        response = build_general_response(header, 3)
    
    elif header["message_id"] == 0x0200:
        location = parse_location(data)
        print(f"Location: {location}")
        response = build_general_response(header, 3)

    if response is not None:
        conn.sendall(response)
        print(f"Sent: {response.hex(' ')}")


def accept_connections(server):
    while True:
        conn, addr = server.accept()

        threading.Thread(
            target=handle_client,
            args=(conn, addr),
            daemon=True
        ).start()


def run_server(host, port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen()

        print(f"Listening on port {port}")

        accept_connections(server)


def main():
    threading.Thread(
        target=run_server,
        args=(HOST, PORT2),
        daemon=True
    ).start()

    run_server(HOST, PORT1)


if __name__ == "__main__":
    main()