import jt808
import h02
import logging
import caltopo
import telegram_logger
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class Decoder:

    def __init__(self, protocol, port):
        self.protocol = protocol
        self.port = port
        self.buffer = b""

    def feed(self, data):
        received_at = datetime.now(timezone.utc)
        self.buffer += data
        frames, self.buffer = (
            self.protocol.extract_frames(self.buffer)
        )

        for frame in frames:
            try:
                self.process_frame(frame, received_at)
            except Exception as e:
                logger.error(f"Frame decoding error: {e}")

    def process_frame(self, frame, received_at):

        if self.protocol is jt808:
            frame = jt808.unescape_frame(frame)

            if len(frame) < 15:
                return

            if not jt808.validate_checksum(frame):
                logger.warning("Invalid checksum")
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

        location["received_at"] = received_at

        location["delay_seconds"] = (
            received_at - location["timestamp"]
        ).total_seconds()

        gps = "OK" if location["gps_valid"] else "INVALID"

        battery = location.get("battery")
        battery_str = f"{battery}%" if battery is not None else "N/A"

        logger.info(
            f"{self.port} | "
            f"{location['protocol'].upper():5} | "
            f"{location['terminal_id']:12} | "
            f"GPS={gps} | "
            f"{location['latitude']:.6f},"
            f"{location['longitude']:.6f} | "
            f"Bat={battery_str} | "
            f"{location['speed']:.1f} km/h | "
            f"Dir={location['direction']} | "
            f"GPS_TIME={location['timestamp'].isoformat()} | "
            f"SERVER_TIME={received_at.isoformat()} | "
            f"Upstream={location['delay_seconds']:.3f}s"
        )

        caltopo.submit(location)
        telegram_logger.submit(location)