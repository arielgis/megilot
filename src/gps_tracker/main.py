import socket
import os
import threading
from dotenv import load_dotenv
from jt808 import (
    parse_header,
    validate_checksum,
    build_registration_response,
     build_general_response, 
     AUTH_TOKEN
)

load_dotenv()
HOST = os.getenv("HOST")
PORT1 = int(os.getenv("PORT1"))
PORT2 = int(os.getenv("PORT2"))


def handle_client(conn, addr):
    print(f"Connected by {addr}")

    with conn:
        while True:
            data = conn.recv(4096)
            

            if not data:
                print(f"Disconnected: {addr}")
                break

            print(f"Received: {data}")
            print(f"HEX: {data.hex(' ')}")
            
            if not validate_checksum(data):
                print("Invalid checksum")
                continue

            header = parse_header(data)
            print(header)

            if header["message_id"] == 0x0100:
                response = build_registration_response(header, 1)
                conn.sendall(response)
                print(f"Sent: {response.hex(' ')}")

            elif header["message_id"] == 0x0102:
                token = data[13:-2]
                result = 0 if token == AUTH_TOKEN else 1

                response = build_general_response(header, 2, result)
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