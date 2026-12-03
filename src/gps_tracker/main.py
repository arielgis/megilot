import requests
import socket
import struct
import os
from dotenv import load_dotenv

load_dotenv()
HOST = os.getenv("HOST")
PORT = int(os.getenv("PORT"))
CALTOPO_CONNECT_KEY = os.getenv("CALTOPO_CONNECT_KEY")
CALTOPO_DEVICE_ID = os.getenv("CALTOPO_DEVICE_ID")
CALTOPO_URL = (
    "https://caltopo.com/api/v1/position/report/"
    + CALTOPO_CONNECT_KEY
)


def main():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(
            socket.SOL_SOCKET,
            socket.SO_REUSEADDR,
            1
        )

        server.bind((HOST, PORT))
        server.listen()

        print(
            f"GPS server listening on port {PORT}",
            flush=True
        )

        while True:
            conn, addr = server.accept()
            print("Device connected", flush=True)

            with conn:
                try:
                    handle_connection(conn)
                except (ConnectionError, OSError) as error:
                    print(f"Connection ended: {error}")

            print("Device disconnected", flush=True)






def send_to_caltopo(latitude, longitude):
    if not CALTOPO_CONNECT_KEY:
        print("CalTopo: Connect Key not configured", flush=True)
        return

    params = {
        "id": CALTOPO_DEVICE_ID,
        "lat": latitude,
        "lng": longitude,
    }

    try:
        response = requests.get(
            CALTOPO_URL,
            params=params,
            timeout=5,
        )
        response.raise_for_status()

        print(
            f"CalTopo OK: {latitude}, {longitude} "
            f"(HTTP {response.status_code})",
            flush=True,
        )

    except requests.RequestException as error:
        print(
            f"CalTopo ERROR: {type(error).__name__}",
            flush=True,
        )


def checksum(data):
    result = 0
    for byte in data:
        result ^= byte
    return result


def escape(data):
    return data.replace(b"\x7d", b"\x7d\x01").replace(
        b"\x7e", b"\x7d\x02"
    )


def unescape(data):
    output = bytearray()
    i = 0

    while i < len(data):
        if data[i] == 0x7D and i + 1 < len(data):
            if data[i + 1] == 0x01:
                output.append(0x7D)
                i += 2
                continue

            if data[i + 1] == 0x02:
                output.append(0x7E)
                i += 2
                continue

        output.append(data[i])
        i += 1

    return bytes(output)


def send_message(conn, msg_id, terminal_id, body,
                 serial=1, version=None):
    props = len(body)

    if version is not None:
        props |= 0x4000
        header = (
            struct.pack(">HHB", msg_id, props, version)
            + terminal_id
            + struct.pack(">H", serial)
        )
    else:
        header = (
            struct.pack(">HH", msg_id, props)
            + terminal_id
            + struct.pack(">H", serial)
        )

    packet = header + body
    packet += bytes([checksum(packet)])

    conn.sendall(b"\x7e" + escape(packet) + b"\x7e")

    print(f"Sent response: 0x{msg_id:04X}", flush=True)


def process_packet(conn, frame):
    packet = unescape(frame)

    if len(packet) < 13:
        return

    if checksum(packet) != 0:
        print("Invalid checksum")
        return

    msg_id, props = struct.unpack(">HH", packet[:4])
    versioned = bool(props & 0x4000)
    body_length = props & 0x03FF

    if versioned:
        if len(packet) < 18:
            return

        version = packet[4]
        terminal_id = packet[5:15]
        serial = struct.unpack(">H", packet[15:17])[0]
        offset = 17
    else:
        version = None
        terminal_id = packet[4:10]
        serial = struct.unpack(">H", packet[10:12])[0]
        offset = 12

    body = packet[offset:-1]

    if len(body) != body_length:
        print("Body length mismatch")
        return

    print(f"Received message: 0x{msg_id:04X}", flush=True)

    if msg_id == 0x0100:
        print("Device registration received")

        response = struct.pack(">HB", serial, 0) + AUTH_TOKEN

        send_message(
            conn, 0x8100, terminal_id, response,
            version=version
        )

    elif msg_id == 0x0102:
        print("Device authentication received")

        response = struct.pack(">HHB", serial, msg_id, 0)

        send_message(
            conn, 0x8001, terminal_id, response,
            version=version
        )

    elif msg_id == 0x0200:
        if len(body) >= 28:
            alarm, status, lat, lon, altitude, speed, direction = (
                struct.unpack(">IIIIHHH", body[:22])
            )

            latitude = lat / 1_000_000
            longitude = lon / 1_000_000

            if status & (1 << 2):
                latitude = -latitude

            if status & (1 << 3):
                longitude = -longitude

            print("GPS LOCATION:")
            print(f"Latitude:  {latitude}")
            print(f"Longitude: {longitude}")
            print(f"Speed:     {speed / 10} km/h")

            print(
                f"https://www.google.com/maps?q="
                f"{latitude},{longitude}",
                flush=True
            )

            # Send location to CalTopo
            if status & (1 << 1):
                print("GPS fix valid", flush=True)
                send_to_caltopo(latitude, longitude)
            else:
                print(
                    "GPS fix not valid - skipping CalTopo",
                    flush=True
                )

        # Acknowledge the GPS message
        response = struct.pack(">HHB", serial, msg_id, 0)

        send_message(
            conn, 0x8001, terminal_id, response,
            version=version
        )

    else:
        print("Other message received")

        response = struct.pack(">HHB", serial, msg_id, 0)

        send_message(
            conn, 0x8001, terminal_id, response,
            version=version
        )


def handle_connection(conn):
    buffer = bytearray()

    while True:
        data = conn.recv(4096)

        if not data:
            break

        buffer.extend(data)

        while True:
            start = buffer.find(b"\x7e")

            if start == -1:
                buffer.clear()
                break

            if start:
                del buffer[:start]

            end = buffer.find(b"\x7e", 1)

            if end == -1:
                break

            frame = bytes(buffer[1:end])
            del buffer[:end + 1]

            if frame:
                process_packet(conn, frame)

        if len(buffer) > 65536:
            buffer.clear()
    

# --- Main Entry Point ---
if __name__ == "__main__":
    main()
