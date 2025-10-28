# utils.py
import struct
import time

# Packet types
PKT_VIDEO = 1
PKT_AUDIO = 2
PKT_CTRL  = 3

# Header format:
# 1 byte: type (1=video,2=audio,3=ctrl)
# 4 bytes: seq (unsigned int)
# 8 bytes: timestamp (double)
# 2 bytes: payload length (unsigned short)  -> rest of UDP payload is the data
HEADER_FMT = "!BI d H"  # but Python struct doesn't accept 'd' like that: we'll build manually below

def make_header(pkt_type: int, seq: int, ts: float, payload_len: int) -> bytes:
    # 1 byte type, 4 byte seq, 8 byte double ts, 2 byte payload_len
    return struct.pack("!B I d H", pkt_type, seq, ts, payload_len)

def parse_header(b: bytes):
    pkt_type, seq, ts, payload_len = struct.unpack("!B I d H", b[:15])
    return pkt_type, seq, ts, payload_len

def now_ts() -> float:
    return time.time()
