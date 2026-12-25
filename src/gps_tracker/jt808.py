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