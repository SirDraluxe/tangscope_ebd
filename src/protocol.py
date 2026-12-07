"""TangScope v1 wire codec and USB-UART client."""
import struct
import time
import zlib
from dataclasses import dataclass

import numpy as np

MAGIC = b'LA9K'
HEADER = struct.Struct('<4B5I')
CONFIG = struct.Struct('<BBHH')
RATE, COUNT, CHANNELS = 27_000_000, 16384, 16
SIZE = COUNT * 2
NONE = 0xffffffff
PING, INFO, SET, ARM, ABORT, STATUS, READ = range(1, 8)
ACK, ERROR, DATA = 0x80, 0x81, 0x82


class WireError(ValueError):
    pass


@dataclass
class Frame:
    kind: int
    ident: int = 0
    trigger: int = NONE
    payload: bytes = b''

    def pack(self):
        capture = self.kind == DATA
        body = HEADER.pack(1, self.kind, CHANNELS if capture else 0, 0, self.ident,
                           RATE if capture else 0, COUNT if capture else 0,
                           self.trigger, len(self.payload)) + self.payload
        return MAGIC + body + struct.pack('<I', zlib.crc32(body))

    def samples(self):
        if self.kind != DATA:
            raise WireError('Sai loại bản ghi.')
        return np.frombuffer(self.payload, dtype='<u2')


class Parser:
    def __init__(self):
        self.buf = bytearray()

    def feed(self, chunk):
        self.buf.extend(chunk)
        frames = []
        while True:
            start = self.buf.find(MAGIC)
            if start < 0:
                del self.buf[:-3]
                break
            del self.buf[:start]
            if len(self.buf) < 28:
                break
            version, kind, channels, flags, ident, rate, count, trig, length = HEADER.unpack_from(self.buf, 4)
            if version != 1 or flags or length > SIZE or kind not in (*range(1, 8), ACK, ERROR, DATA):
                raise WireError('Header không hợp lệ.')
            if kind == DATA and ((channels, rate, count, length) != (CHANNELS, RATE, COUNT, SIZE)
                                 or (trig != NONE and trig >= COUNT)):
                raise WireError('Sai cấu hình hoặc độ dài bản ghi.')
            if kind != DATA and length > 256:
                raise WireError('Gói điều khiển quá dài.')
            end = 28 + length
            if len(self.buf) < end + 4:
                break
            if zlib.crc32(self.buf[4:end]) != struct.unpack_from('<I', self.buf, end)[0]:
                raise WireError('CRC32 sai. Bản ghi bị loại.')
            frames.append(Frame(kind, ident, trig, bytes(self.buf[28:end])))
            del self.buf[:end + 4]
        return frames


class Client:
    def __init__(self, port, baud, cancelled=lambda: False):
        self.port, self.baud, self.cancelled = port, baud, cancelled
        self.ident = 0

    def request(self, kind, payload=b'', timeout=1.5, progress=None):
        self.port.write(Frame(kind, self.ident, payload=payload).pack())
        parser = Parser()
        last_percent = -1
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.cancelled() and kind != ABORT:
                raise InterruptedError('Đã hủy.')
            chunk = self.port.read(max(1, min(4096, self.port.in_waiting)))
            frames = parser.feed(chunk)
            if chunk and progress:
                percent = min(99, (100*len(parser.buf))//(SIZE+32)) if not frames else 100
                if percent != last_percent:
                    progress(percent)
                    last_percent = percent
            for frame in frames:
                if frame.ident != self.ident:
                    continue
                if frame.kind == ERROR:
                    raise WireError(frame.payload.decode(errors='replace') or 'FPGA báo lỗi.')
                if kind == READ and frame.kind == DATA:
                    return frame
                if frame.kind == ACK and frame.payload[:1] == bytes([kind]):
                    if kind != READ:
                        return frame.payload[1:]
        raise TimeoutError('Hết thời gian chờ phản hồi hoặc frame chưa đủ.')

    def capture(self, config, status, progress=None):
        self.ident = (self.ident + 1) & NONE
        self.port.reset_input_buffer()
        try:
            self.request(SET, CONFIG.pack(*config))
            self.request(ARM)
            status('Đang chờ trigger')
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                state = self.request(STATUS)
                if state == b'\x02':
                    break
                if state != b'\x01':
                    raise WireError('Trạng thái capture không hợp lệ.')
                time.sleep(.02)
            else:
                raise TimeoutError('Chưa gặp trigger sau 30 giây.')
            status('Đang nhận bản ghi')
            return self.request(READ, timeout=2 + (SIZE+32)*12 / self.baud, progress=progress)
        except Exception:
            try:
                self.request(ABORT, timeout=.4)
            except Exception:
                pass
            raise
