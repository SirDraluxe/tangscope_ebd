import queue
import threading
import time
import numpy as np
import serial
from PySide6.QtCore import QThread, Signal
from protocol import (Parser, Frame, Client, CONFIG, PING, INFO, SET, ARM, ABORT,
                      STATUS, READ, ACK, DATA, ERROR, NONE)
from signals import demo_words, channel, edges


class DemoPort:
    """Same command/response interface as the FPGA, including fragmented reads."""
    def __init__(self):
        self.parser = Parser()
        self.pending = bytearray()
        self.words = demo_words()
        self.ready, self.trigger = False, NONE
        self.config = (0,0,0,0)
        self.armed = False

    @property
    def in_waiting(self):
        return min(1024,len(self.pending))

    def reset_input_buffer(self):
        self.pending.clear()

    def read(self,n):
        data = bytes(self.pending[:n])
        del self.pending[:n]
        if not data:
            time.sleep(.005)
        return data

    def write(self,data):
        for cmd in self.parser.feed(data):
            extra = b''
            if cmd.kind == INFO:
                extra = b'Tang Nano 9K / simulator'
            elif cmd.kind == SET:
                self.config = CONFIG.unpack(cmd.payload)
            elif cmd.kind == ARM:
                mode,ch,mask,value = self.config
                self.armed = True
                self.ready = True
                self.trigger = NONE
                if mode:
                    hits = (np.flatnonzero((self.words & mask) == (value & mask)) if mode == 3
                            else edges(channel(self.words,ch))[mode-1])
                    self.ready = bool(len(hits))
                    if self.ready:
                        self.trigger = int(hits[0])
            elif cmd.kind == STATUS:
                extra = bytes([2 if self.ready else int(self.armed)])
            elif cmd.kind == ABORT:
                self.ready = self.armed = False
            elif cmd.kind == READ and self.ready:
                self.pending.extend(Frame(DATA,cmd.ident,self.trigger,self.words.astype('<u2').tobytes()).pack())
                self.ready = self.armed = False
                continue
            elif cmd.kind != PING:
                self.pending.extend(Frame(ERROR,cmd.ident,payload=b'Bad command/state').pack())
                continue
            self.pending.extend(Frame(ACK,cmd.ident,payload=bytes([cmd.kind])+extra).pack())

    def close(self):
        pass


class DeviceThread(QThread):
    progress = Signal(int)
    connected = Signal(str)
    status = Signal(str)
    data = Signal(object)
    failed = Signal(str)
    idle = Signal()

    def __init__(self, name, baud):
        super().__init__()
        self.name, self.baud = name, baud
        self.jobs = queue.Queue()
        self.cancel = threading.Event()
        self.stop = threading.Event()

    def run(self):
        port = None
        try:
            port = DemoPort() if self.name is None else serial.Serial(self.name,self.baud,timeout=.03,write_timeout=.5)
            client = Client(port,self.baud,self.cancel.is_set)
            port.reset_input_buffer()
            client.request(PING)
            info = client.request(INFO)
            self.connected.emit(info.decode('utf8',errors='replace'))
            while not self.stop.is_set():
                try:
                    config = self.jobs.get(timeout=.05)
                except queue.Empty:
                    continue
                try:
                    self.data.emit(client.capture(config,self.status.emit,self.progress.emit))
                except (ValueError,TimeoutError,InterruptedError) as exc:
                    self.failed.emit(str(exc))
                finally:
                    self.idle.emit()
        except Exception as exc:
            self.failed.emit(str(exc))
        finally:
            if port is not None:
                port.close()

    def shutdown(self):
        self.stop.set()
        self.cancel.set()
