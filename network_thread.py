# network_thread.py
from PyQt6.QtCore import QThread, pyqtSignal
import socket
import time
from queue import Queue, Empty
from utils import make_header, parse_header, PKT_AUDIO, PKT_VIDEO, PKT_CTRL, now_ts
from zeroconf import Zeroconf, ServiceInfo, ServiceBrowser
import threading

MAX_UDP = 65507
VIDEO_PORT = 50000
AUDIO_PORT = 50001
CTRL_PORT  = 50002

class SimpleJitterBuffer:
    def __init__(self, maxsize=64):
        self.buf = {}
        self.expected = 0
        self.maxsize = maxsize

    def push(self, seq, ts, data):
        if len(self.buf) > self.maxsize:
            # drop oldest
            oldest = min(self.buf.keys())
            del self.buf[oldest]
        self.buf[seq] = (ts, data)

    def pop_in_order(self):
        if self.expected in self.buf:
            val = self.buf.pop(self.expected)
            self.expected += 1
            return val
        return None

class NetworkThread(QThread):
    # signals to GUI
    remote_video_frame = pyqtSignal(bytes, float)  # jpeg bytes, timestamp
    remote_audio_chunk = pyqtSignal(bytes, float)  # pcm bytes, timestamp
    status = pyqtSignal(str)

    def __init__(self, bind_ip="0.0.0.0"):
        super().__init__()
        self.bind_ip = bind_ip
        self.running = False
        # queues
        self.outgoing_queue: Queue = Queue()  # expects tuples ("video"/"audio", seq, ts, data)
        self.peer_addr = None  # (ip, video_port)
        # sockets
        self.udp_video_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_audio_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_video_sock.bind((bind_ip, VIDEO_PORT))
        self.udp_audio_sock.bind((bind_ip, AUDIO_PORT))
        self.udp_video_sock.setblocking(False)
        self.udp_audio_sock.setblocking(False)
        self.threads = []
        # zeroconf
        self.zeroconf = None
        self.service_name = None

    def advertise(self, name="P2PVideo"):
        desc = {'name': name}
        info = ServiceInfo("_p2pchat._udp.local.",
                           f"{name}._p2pchat._udp.local.",
                           addresses=[socket.inet_aton(self.bind_ip)],
                           port=CTRL_PORT,
                           properties=desc)
        self.zeroconf = Zeroconf()
        self.zeroconf.register_service(info)
        self.service_name = f"{name}._p2pchat._udp.local."
        self.status.emit(f"Advertised as {name}")

    def browse(self, on_found):
        # on_found(name, ip)
        class Listener:
            def __init__(self, outer):
                self.outer = outer
            def remove_service(self, zeroconf, type, name):
                pass
            def add_service(self, zeroconf, type, name):
                info = zeroconf.get_service_info(type, name)
                if info and info.addresses:
                    ip = socket.inet_ntoa(info.addresses[0])
                    on_found(name, ip)
        Zeroconf().close()  # avoid keeping a global instance in this small sample
        z = Zeroconf()
        ServiceBrowser(z, "_p2pchat._udp.local.", Listener(self))

    def set_peer_manual(self, ip):
        self.peer_addr = (ip, VIDEO_PORT, AUDIO_PORT)
        self.status.emit(f"Peer set: {ip}")

    def stop(self):
        self.running = False
        try:
            if self.zeroconf:
                self.zeroconf.close()
        except Exception:
            pass

    def run(self):
        self.running = True
        self.status.emit("Network thread started")
        seq = 0

        # separate reader threads for UDP so recvnonblocking + sleep loop doesn't block everything
        def udp_reader(sock, typ):
            while self.running:
                try:
                    data, addr = sock.recvfrom(MAX_UDP)
                    if not data:
                        continue
                    # parse header
                    if len(data) < 15:
                        continue
                    pkt_type, pseq, pts, payload_len = parse_header(data[:15])
                    payload = data[15:15+payload_len]
                    if pkt_type == PKT_VIDEO:
                        self.remote_video_frame.emit(payload, pts)
                    elif pkt_type == PKT_AUDIO:
                        self.remote_audio_chunk.emit(payload, pts)
                except BlockingIOError:
                    time.sleep(0.001)
                except Exception as e:
                    print("udp reader err", e)
                    time.sleep(0.01)

        t1 = threading.Thread(target=udp_reader, args=(self.udp_video_sock, 'video'), daemon=True)
        t2 = threading.Thread(target=udp_reader, args=(self.udp_audio_sock, 'audio'), daemon=True)
        t1.start(); t2.start()
        self.threads.extend([t1, t2])

        while self.running:
            try:
                item = self.outgoing_queue.get(timeout=0.05)
            except:
                continue
            # item: ("video"/"audio", seq, ts, data)
            kind, pseq, pts, data = item
            if self.peer_addr is None:
                continue
            if kind == "video":
                addr = (self.peer_addr[0], VIDEO_PORT)
                pkt = make_header(PKT_VIDEO, pseq, pts, len(data)) + data
                try:
                    self.udp_video_sock.sendto(pkt, addr)
                except Exception as e:
                    print("send video err", e)
            elif kind == "audio":
                addr = (self.peer_addr[0], AUDIO_PORT)
                pkt = make_header(PKT_AUDIO, pseq, pts, len(data)) + data
                try:
                    self.udp_audio_sock.sendto(pkt, addr)
                except Exception as e:
                    print("send audio err", e)
        self.status.emit("Network thread stopped")
