"""Linux/macOS serial integration with a paced virtual FPGA. No physical board."""
import os
import pty
import select
import threading
import time
import tty
import serial
from device import DemoPort
from protocol import Client, PING, INFO, SIZE, RATE
from signals import demo_words

baud=460800
master,slave=pty.openpty()
tty.setraw(slave)
stop=threading.Event()
def fpga():
    emu=DemoPort()
    while not stop.is_set():
        if not select.select([master],[],[],.05)[0]: continue
        emu.write(os.read(master,4096))
        t=time.monotonic()
        total=0
        while emu.pending and not stop.is_set():
            chunk=emu.read(256)
            total+=len(chunk)
            time.sleep(max(0,t+total*10/baud-time.monotonic()))
            os.write(master,chunk)

if __name__=='__main__':
    thread=threading.Thread(target=fpga)
    thread.start()
    try:
        with serial.Serial(os.ttyname(slave),baud,timeout=.03) as port:
            client=Client(port,baud)
            client.request(PING)
            client.request(INFO)
            elapsed=[]
            for i in range(5):
                t=time.monotonic()
                f=client.capture((1,0,0,0),lambda _:None)
                assert f.payload==demo_words().astype('<u2').tobytes() and f.trigger==270
                elapsed.append(time.monotonic()-t)
            print('5/5 capture qua pySerial + PTY · 460800 baud, 8N1 mô phỏng:',[round(v,3) for v in elapsed],'s')
    finally:
        stop.set()
        thread.join()
        os.close(master)
        os.close(slave)
