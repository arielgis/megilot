from enum import IntEnum, IntFlag
from datetime import datetime, timezone

class MessageID(IntEnum):
    HEARTBEAT = 0x0002
    LOGOUT = 0x0003
    REGISTRATION = 0x0100
    AUTHENTICATION = 0x0102
    LOCATION_REPORT = 0x0200
    GENERAL_RESPONSE = 0x8001
    REGISTRATION_RESPONSE = 0x8100

class AdditionalFieldID(IntEnum):
    BATTERY_FIELD_ID = 0xE1


class ResponseResult(IntEnum):
    SUCCESS = 0
    FAILURE = 1


class LocationStatus(IntFlag):
    GPS_VALID = 1 << 1
    SOUTH = 1 << 2
    WEST = 1 << 3


AUTH_TOKEN = b"123456"

FRAME_DELIMITER = b"\x7e"
ESCAPE_BYTE = b"\x7d"
ESCAPED_ESCAPE_BYTE = b"\x7d\x01"
ESCAPED_FRAME_DELIMITER = b"\x7d\x02"

HEADER_LENGTH = 12
BODY_LENGTH_MASK = 0x03FF
MIN_LOCATION_BODY_LENGTH = 28

COORDINATE_SCALE = 1_000_000
SPEED_SCALE = 10

def parse_header(data):
    message = data[1:-1]

    return {
        "message_id": int.from_bytes(message[0:2], "big"),
        "body_length": int.from_bytes(message[2:4], "big") & BODY_LENGTH_MASK,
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
    message = message.replace(ESCAPE_BYTE, ESCAPED_ESCAPE_BYTE)
    message = message.replace(FRAME_DELIMITER, ESCAPED_FRAME_DELIMITER)

    return FRAME_DELIMITER + message + FRAME_DELIMITER


def build_registration_response(header, serial_number):
    body = (
        header["serial_number"].to_bytes(2, "big")
        + bytes([ResponseResult.SUCCESS])
        + AUTH_TOKEN
    )

    return build_message(
        message_id=MessageID.REGISTRATION_RESPONSE,
        terminal_id=header["terminal_id"],
        serial_number=serial_number,
        body=body,
    )


def build_general_response(header, serial_number,
                           result=ResponseResult.SUCCESS):
    body = (
        header["serial_number"].to_bytes(2, "big")
        + header["message_id"].to_bytes(2, "big")
        + bytes([result])
    )

    return build_message(
        message_id=MessageID.GENERAL_RESPONSE,
        terminal_id=header["terminal_id"],
        serial_number=serial_number,
        body=body,
    )


def unescape_frame(data):
    message = data[1:-1]

    message = message.replace(
        ESCAPED_FRAME_DELIMITER, FRAME_DELIMITER
    )
    message = message.replace(
        ESCAPED_ESCAPE_BYTE, ESCAPE_BYTE
    )

    return FRAME_DELIMITER + message + FRAME_DELIMITER


def extract_frames(buffer):
    frames = []

    while True:
        start = buffer.find(FRAME_DELIMITER)

        if start == -1:
            return frames, b""

        buffer = buffer[start:]
        end = buffer.find(FRAME_DELIMITER, 1)

        if end == -1:
            return frames, buffer

        if end > 1:
            frames.append(buffer[:end + 1])
            buffer = buffer[end + 1:]
        else:
            buffer = buffer[1:]



def parse_location(data):
    body = data[1 + HEADER_LENGTH:-2]

    if len(body) < MIN_LOCATION_BODY_LENGTH:
        raise ValueError("Incomplete location message")

    status = LocationStatus(
        int.from_bytes(body[4:8], "big")
    )

    latitude = int.from_bytes(body[8:12], "big") / COORDINATE_SCALE
    longitude = int.from_bytes(body[12:16], "big") / COORDINATE_SCALE

    if status & LocationStatus.SOUTH:
        latitude = -latitude

    if status & LocationStatus.WEST:
        longitude = -longitude

    additional = parse_additional_fields(
        body[MIN_LOCATION_BODY_LENGTH:]     
    )

    battery_data = additional.get(AdditionalFieldID.BATTERY_FIELD_ID)

    battery = (
        battery_data[0]
        if battery_data and len(battery_data) == 1
        and battery_data[0] <= 100
        else None
    )

    return {
        "latitude": latitude,
        "longitude": longitude,
        "gps_valid": bool(status & LocationStatus.GPS_VALID),
        "altitude": int.from_bytes(body[16:18], "big"),
        "speed": int.from_bytes(body[18:20], "big") / SPEED_SCALE,
        "direction": int.from_bytes(body[20:22], "big"),
        "timestamp": datetime.strptime(
                        body[22:28].hex(),
                        "%y%m%d%H%M%S"
                    ).replace(tzinfo=timezone.utc),
        "battery": battery,
    }


def parse_additional_fields(data):
    fields = {}
    offset = 0

    while offset + 2 <= len(data):
        field_id = data[offset]
        length = data[offset + 1]
        offset += 2

        if offset + length > len(data):
            break

        fields[field_id] = data[offset:offset + length]
        offset += length

    return fields