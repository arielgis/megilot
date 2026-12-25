
import socket
import threading


BUFFER_SIZE = 4096
CONNECT_TIMEOUT = 10


def forward(source, destination, direction, callback=None):
    try:
        while True:
            data = source.recv(BUFFER_SIZE)

            if not data:
                break

            print(f"[{direction}] {data.hex(' ')}")

            destination.sendall(data)
            if callback is not None:
                try:
                    callback(data)
                except Exception as e:
                    print(f"Decoder error: {e}")

    except OSError as e:
        print(f"[{direction}] Error: {e}")

    finally:
        try:
            destination.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle_proxy(conn, remote_host, remote_port, callback=None):
    with conn:
        try:
            upstream = socket.create_connection(
                (remote_host, remote_port),
                timeout=CONNECT_TIMEOUT
            )

            upstream.settimeout(None)

        except OSError as e:
            print(f"Upstream connection failed: {e}")
            return

        with upstream:
            print(
                f"Connected to upstream "
                f"{remote_host}:{remote_port}"
            )

            thread = threading.Thread(
                target=forward,
                args=(conn, upstream, "Tracker -> Vendor", callback)
            )

            thread.start()

            forward(upstream, conn, "Vendor -> Tracker")

            thread.join()
