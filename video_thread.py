import cv2
import socket
import struct
import pickle
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal, QMutex
from PyQt6.QtGui import QImage, QPixmap


class VideoCaptureThread(QThread):
    frame_ready = pyqtSignal(QPixmap)

    def __init__(self, target_ip, port, preview_only=False):
        super().__init__()
        self.target_ip = target_ip
        self.port = port
        self.preview_only = preview_only
        self.running = True
        self.paused = False
        self.mutex = QMutex()

    def run(self):
        if self.preview_only:
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                print("❌ Cannot access camera.")
                return

            while self.running:
                if self.paused:
                    placeholder = np.zeros((300, 400, 3), dtype=np.uint8)
                    cv2.putText(placeholder, "Camera Off", (100, 160),
                                cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                    self.emit_frame(placeholder)
                    self.msleep(200)
                    continue

                ret, frame = cap.read()
                if not ret:
                    continue
                self.emit_frame(frame)
            cap.release()
            return

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((self.target_ip, self.port))
        sock.settimeout(1.0)

        while self.running:
            if self.paused:
                self.msleep(200)
                continue

            try:
                packet, _ = sock.recvfrom(65536)
                if not packet:
                    continue
                frame_data = pickle.loads(packet)
                frame = cv2.imdecode(np.frombuffer(frame_data, dtype=np.uint8), cv2.IMREAD_COLOR)
                if frame is not None:
                    self.emit_frame(frame)
            except socket.timeout:
                continue
            except Exception as e:
                print("Video receive error:", e)
                continue

        sock.close()

    def emit_frame(self, frame):
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        bytes_per_line = ch * w
        qimg = QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)
        pixmap = QPixmap.fromImage(qimg)
        self.frame_ready.emit(pixmap)

    def toggle_camera(self):
        self.paused = not self.paused
        print("📷 Camera paused:", self.paused)

    def stop(self):
        self.running = False
        self.wait()
