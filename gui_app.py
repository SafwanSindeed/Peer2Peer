import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QPushButton,
    QMessageBox, QStackedWidget
)
from PyQt6.QtGui import QFont, QPixmap, QPalette, QColor
from PyQt6.QtCore import Qt

from discovery import DiscoveryThread
from video_thread import VideoCaptureThread
from audio_thread import AudioCaptureThread


class JoinWindow(QWidget):
    def __init__(self, switch_to_chat_callback):
        super().__init__()
        self.switch_to_chat = switch_to_chat_callback
        self.discovery_thread = None
        self.selected_ip = None
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(40, 30, 40, 30)
        layout.setSpacing(20)

        title = QLabel("Join a P2P Video Chat")
        title.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Select a peer from LAN discovery or enter an IP manually.")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)

        hbox = QHBoxLayout()
        self.peerListWidget = QListWidget()
        self.peerListWidget.setFixedWidth(250)
        self.peerListWidget.itemClicked.connect(self.peer_selected)
        hbox.addWidget(self.peerListWidget)

        right_box = QVBoxLayout()
        self.ip_entry = QLineEdit()
        self.ip_entry.setPlaceholderText("Enter peer IP manually...")
        right_box.addWidget(self.ip_entry)

        self.connect_button = QPushButton("Connect")
        self.connect_button.clicked.connect(self.connect_clicked)
        right_box.addWidget(self.connect_button)

        hbox.addLayout(right_box)
        layout.addLayout(hbox)
        self.setLayout(layout)

        self.setStyleSheet("""
            QWidget { background-color: #1e1e1e; color: #dddddd; }
            QListWidget { background-color: #2b2b2b; border: 1px solid #444; border-radius: 6px; padding: 6px; }
            QLineEdit { background-color: #2b2b2b; border: 1px solid #555; color: #eee; border-radius: 6px; padding: 6px; }
            QPushButton { background-color: #0078d7; color: white; font-weight: bold; border-radius: 6px; padding: 8px 12px; }
            QPushButton:hover { background-color: #005fa3; }
        """)

    def start_discovery(self):
        self.discovery_thread = DiscoveryThread()
        self.discovery_thread.peer_found.connect(self.add_peer)
        self.discovery_thread.start()

    def add_peer(self, ip):
        for i in range(self.peerListWidget.count()):
            if self.peerListWidget.item(i).text() == ip:
                return
        self.peerListWidget.addItem(ip)

    def peer_selected(self, item):
        self.selected_ip = item.text()
        self.ip_entry.setText(self.selected_ip)

    def connect_clicked(self):
        ip = self.ip_entry.text().strip()
        if not ip:
            QMessageBox.warning(self, "No IP", "Please select or enter a peer IP.")
            return
        self.switch_to_chat(ip)


class ChatWindow(QWidget):
    def __init__(self, peer_ip):
        super().__init__()
        self.peer_ip = peer_ip
        self.video_thread = None
        self.local_thread = None
        self.audio_send = None
        self.audio_recv = None
        self.init_ui()
        self.start_threads()

    def init_ui(self):
        layout = QVBoxLayout()
        title = QLabel(f"Connected to {self.peer_ip}")
        title.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        video_box = QHBoxLayout()
        self.local_video = QLabel("You")
        self.local_video.setFixedSize(400, 300)
        self.local_video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.local_video.setStyleSheet("background-color: #2e2e2e; border: 2px solid #444; border-radius: 8px; color: #bbb;")
        video_box.addWidget(self.local_video)

        self.remote_video = QLabel("Peer")
        self.remote_video.setFixedSize(400, 300)
        self.remote_video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.remote_video.setStyleSheet("background-color: #2e2e2e; border: 2px solid #444; border-radius: 8px; color: #bbb;")
        video_box.addWidget(self.remote_video)
        layout.addLayout(video_box)

        controls = QHBoxLayout()
        self.mute_btn = QPushButton("Mute")
        self.mute_btn.clicked.connect(self.toggle_mute)
        self.cam_btn = QPushButton("Camera Off")
        self.cam_btn.clicked.connect(self.toggle_camera)
        controls.addWidget(self.mute_btn)
        controls.addWidget(self.cam_btn)
        layout.addLayout(controls)

        self.setLayout(layout)
        self.setStyleSheet("""
            QWidget { background-color: #1c1c1c; color: #dddddd; }
            QPushButton { background-color: #0078d7; color: white; font-weight: bold; border-radius: 6px; padding: 8px 14px; }
            QPushButton:hover { background-color: #005fa3; }
        """)

    def start_threads(self):
        self.video_thread = VideoCaptureThread(self.peer_ip, 5001)
        self.video_thread.frame_ready.connect(self.update_remote_video)
        self.video_thread.start()

        self.local_thread = VideoCaptureThread("localhost", 0, preview_only=True)
        self.local_thread.frame_ready.connect(self.update_local_video)
        self.local_thread.start()

        self.audio_send = AudioCaptureThread(self.peer_ip, 5000, mode="send")
        self.audio_recv = AudioCaptureThread("", 5000, mode="receive")
        self.audio_send.start()
        self.audio_recv.start()

    def update_remote_video(self, frame):
        self.remote_video.setPixmap(frame.scaled(400, 300, Qt.AspectRatioMode.KeepAspectRatio))

    def update_local_video(self, frame):
        self.local_video.setPixmap(frame.scaled(400, 300, Qt.AspectRatioMode.KeepAspectRatio))

    def toggle_mute(self):
        self.audio_send.toggle_mic()
        self.mute_btn.setText("Unmute" if self.audio_send.paused else "Mute")

    def toggle_camera(self):
        self.local_thread.toggle_camera()
        self.cam_btn.setText("Camera On" if self.local_thread.paused else "Camera Off")

    def stop_threads(self):
        for t in [self.video_thread, self.local_thread, self.audio_send, self.audio_recv]:
            if t:
                t.stop()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("P2P Video Chat")
        self.resize(900, 650)

        self.stack = QStackedWidget()
        self.join_window = JoinWindow(self.switch_to_chat)
        self.stack.addWidget(self.join_window)
        self.setCentralWidget(self.stack)
        self.join_window.start_discovery()

    def switch_to_chat(self, ip):
        chat = ChatWindow(ip)
        self.stack.addWidget(chat)
        self.stack.setCurrentWidget(chat)

    def closeEvent(self, event):
        current = self.stack.currentWidget()
        if isinstance(current, ChatWindow):
            current.stop_threads()
        event.accept()


def run_app():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
