def parse_header(data):
    message = data[1:-1]

    return {
        "message_id": int.from_bytes(message[0:2], "big"),
        "body_length": int.from_bytes(message[2:4], "big") & 0x03FF,
        "terminal_id": message[4:10].hex(),
        "serial_number": int.from_bytes(message[10:12], "big"),
    }

def validate_checksum(data):
    checksum = 0

    for byte in data[1:-2]:
        checksum ^= byte

    return checksum == data[-2]



def build_message(message_id, terminal_id, serial_number, body):
    header = (
        message_id.to_bytes(2, "big")
        + len(body).to_bytes(2, "big")
        + bytes.fromhex(terminal_id)
        + serial_number.to_bytes(2, "big")
    )

    message = header + body

    checksum = 0
    for byte in message:
        checksum ^= byte

    message += bytes([checksum])

    # JT808 byte escaping
    message = message.replace(b"\x7d", b"\x7d\x01")
    message = message.replace(b"\x7e", b"\x7d\x02")

    return b"\x7e" + message + b"\x7e"



AUTH_TOKEN = b"123456"


def build_registration_response(header, serial_number):
    body = (
        header["serial_number"].to_bytes(2, "big")
        + b"\x00"
        + AUTH_TOKEN
    )

    return build_message(
        message_id=0x8100,
        terminal_id=header["terminal_id"],
        serial_number=serial_number,
        body=body,
    )


def build_general_response(header, serial_number, result=0):
    body = (
        header["serial_number"].to_bytes(2, "big")
        + header["message_id"].to_bytes(2, "big")
        + bytes([result])
    )

    return build_message(
        message_id=0x8001,
        terminal_id=header["terminal_id"],
        serial_number=serial_number,
        body=body,
    )


def unescape_frame(data):
    message = data[1:-1]

    message = message.replace(b"\x7d\x02", b"\x7e")
    message = message.replace(b"\x7d\x01", b"\x7d")

    return b"\x7e" + message + b"\x7e"


def extract_frames(buffer):
    frames = []

    while True:
        start = buffer.find(b"\x7e")

        if start == -1:
            return frames, b""

        buffer = buffer[start:]
        end = buffer.find(b"\x7e", 1)

        if end == -1:
            return frames, buffer

        if end > 1:
            frames.append(buffer[:end + 1])
            buffer = buffer[end + 1:]
        else:
            buffer = buffer[1:]