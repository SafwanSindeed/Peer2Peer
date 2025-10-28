import pyaudio
import socket
import threading


class AudioCaptureThread(threading.Thread):
    def __init__(self, ip, port, mode="send"):
        super().__init__(daemon=True)
        self.ip = ip
        self.port = port
        self.mode = mode
        self.running = True
        self.paused = False

        self.chunk = 1024
        self.format = pyaudio.paInt16
        self.channels = 1
        self.rate = 44100
        self.p = pyaudio.PyAudio()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        if self.mode == "receive":
            self.sock.bind(("", self.port))

    def run(self):
        if self.mode == "send":
            self.run_sender()
        else:
            self.run_receiver()

    def run_sender(self):
        stream = self.p.open(format=self.format, channels=self.channels,
                             rate=self.rate, input=True, frames_per_buffer=self.chunk)
        while self.running:
            if self.paused:
                continue
            data = stream.read(self.chunk, exception_on_overflow=False)
            self.sock.sendto(data, (self.ip, self.port))
        stream.stop_stream()
        stream.close()

    def run_receiver(self):
        stream = self.p.open(format=self.format, channels=self.channels,
                             rate=self.rate, output=True, frames_per_buffer=self.chunk)
        while self.running:
            try:
                data, _ = self.sock.recvfrom(2048)
                stream.write(data)
            except Exception:
                continue
        stream.stop_stream()
        stream.close()

    def toggle_mic(self):
        self.paused = not self.paused
        print("🎙️ Mic paused:", self.paused)

    def stop(self):
        self.running = False
        self.sock.close()
        self.p.terminate()
