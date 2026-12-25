import socket

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
    client.connect(("192.168.10.38", 5015))
    client.sendall(b"Hello from GPS tracker")
    