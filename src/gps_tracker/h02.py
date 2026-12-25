
from datetime import datetime, timezone


FRAME_START = b"*"
FRAME_END = b"#"

SPEED_SCALE = 1.852  # Knots to km/h


def extract_frames(buffer):
    frames = []

    while True:
        start = buffer.find(FRAME_START)

        if start == -1:
            return frames, b""

        buffer = buffer[start:]
        end = buffer.find(FRAME_END, 1)

        if end == -1:
            return frames, buffer

        frames.append(buffer[:end + 1])
        buffer = buffer[end + 1:]


def parse_coordinate(value, hemisphere):
    raw = float(value)

    degrees = int(raw / 100)
    minutes = raw - degrees * 100

    coordinate = degrees + minutes / 60

    if hemisphere in ("S", "W"):
        coordinate = -coordinate

    return coordinate


def parse_header(data):
    fields = data.decode("ascii").strip("*#").split(",")

    return {
        "manufacturer": fields[0],
        "terminal_id": fields[1],
        "message_id": fields[2]
    }


def parse_location(data):
    fields = data.decode("ascii").strip("*#").split(",")

    if len(fields) < 12 or fields[2] != "V8":
        raise ValueError("Unsupported location message")

    timestamp = datetime.strptime(
        fields[11] + fields[3],
        "%d%m%y%H%M%S"
    ).replace(tzinfo=timezone.utc)

    return {
        "latitude": parse_coordinate(fields[5], fields[6]),
        "longitude": parse_coordinate(fields[7], fields[8]),
        "gps_valid": fields[4] == "A",
        "speed": float(fields[9]) * SPEED_SCALE,
        "direction": float(fields[10]),
        "timestamp": timestamp,
        "altitude": None,
        "satellites": int(fields[17]) if len(fields) > 17 else None,
        "signal_strength": int(fields[18]) if len(fields) > 18 else None,
        "voltage": int(fields[19]) / 10 if len(fields) > 19 else None,
        "battery": int(fields[20]) if len(fields) > 20 else None,
    }

