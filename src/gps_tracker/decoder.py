import jt808
import h02


class Decoder:

    def __init__(self, protocol):
        self.protocol = protocol
        self.buffer = b""

    def feed(self, data):
        self.buffer += data

        frames, self.buffer = (
            self.protocol.extract_frames(self.buffer)
        )

        for frame in frames:
            try:
                self.process_frame(frame)
            except Exception as e:
                print(f"Frame decoding error: {e}")

    def process_frame(self, frame):

        if self.protocol is jt808:
            frame = jt808.unescape_frame(frame)

            if len(frame) < 15:
                return

            if not jt808.validate_checksum(frame):
                print("Invalid checksum")
                return

            header = jt808.parse_header(frame)

            if header["message_id"] != jt808.MessageID.LOCATION_REPORT:
                return

        elif self.protocol is h02:
            header = h02.parse_header(frame)

            if header["message_id"] != "V8":
                return

        else:
            raise ValueError("Unsupported protocol")

        location = self.protocol.parse_location(frame)

        location["terminal_id"] = header["terminal_id"]
        location["protocol"] = self.protocol.__name__

        print(f"[LOCATION] {location}") 