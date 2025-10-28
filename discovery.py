from PyQt6.QtCore import QThread, pyqtSignal
import socket
import time

class DiscoveryThread(QThread):
    peer_found = pyqtSignal(str)  # emit when a peer is found

    def __init__(self, port=9999):
        super().__init__()
        self.running = True
        self.port = port

    def run(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.bind(("", self.port))

        message = b"DISCOVER_P2P_PEER"

        while self.running:
            # broadcast discovery ping
            sock.sendto(message, ('<broadcast>', self.port))
            sock.settimeout(1)
            try:
                data, addr = sock.recvfrom(1024)
                if data == b"DISCOVER_P2P_PEER":
                    ip = addr[0]
                    self.peer_found.emit(ip)  # 🔥 tell GUI a peer was found
            except socket.timeout:
                pass

            time.sleep(2)

    def stop(self):
        self.running = False
