"""Run with python checks.py [--minutes 60]. Optional psutil measures RSS."""
import argparse
import os
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path
import numpy as np
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import app
from device import DemoPort
from files import open_capture,save_project,export_file
from protocol import *
from signals import channel,cycles,edges,measure,uart,spi,i2c,pwm


class Tests(unittest.TestCase):
    def setUp(self):
        self.port=DemoPort()
        self.client=Client(self.port,460800)
        self.frame=self.client.capture((1,0,0,0),lambda _:None)
        self.bits=[channel(self.frame.samples(),i) for i in range(16)]

    def test_wire(self):
        raw=self.frame.pack()
        self.assertEqual(len(raw),32800)
        parser=Parser()
        out=[]
        for byte in b'garbage'+raw+raw: out+=parser.feed(bytes([byte]))
        self.assertEqual(out,[self.frame]*2)
        bad=bytearray(raw)
        bad[30]^=1
        with self.assertRaises(WireError): Parser().feed(bad)
        self.assertEqual(Parser().feed(raw[:-1]),[])
        bad=bytearray(raw)
        bad[24:28]=struct.pack('<I',50000)
        with self.assertRaises(WireError): Parser().feed(bad)

    def test_uart_status_trigger(self):
        self.assertIn(b'9K',self.client.request(INFO))
        for mode,expected in [(0,NONE),(1,270),(2,90),(3,0)]:
            self.assertEqual(self.client.capture((mode,0,1,1),lambda _:None).trigger,expected)
        self.client.cancelled=lambda:True
        with self.assertRaises(InterruptedError):
            self.client.capture((0,0,0,0),lambda _:None)
        self.assertFalse(self.port.armed)

    def test_decoders(self):
        b=self.bits
        self.assertEqual([v.strip() for _,_,v in uart(b[2],115200,'None',1)],
                         ['0x54','0x41','0x4E','0x47'])
        self.assertEqual([v for _,_,v in spi(*b[3:7],0)],['MOSI 0x9F · MISO 0x42','MOSI 0xA5 · MISO 0x3C'])
        self.assertEqual([v for _,_,v in i2c(*b[7:9])],['START','Địa chỉ 0x50 W · ACK','0x34 · ACK','STOP'])
        self.assertIn('33.33 %',next(pwm(b[0]))[2])
        m=measure(self.frame.samples(),1,0,91)
        self.assertIn('1000.00 ns',m['Trễ / pha so với kênh chuẩn'])
        self.assertTrue(int(m['Glitch (xung ngắn hơn ngưỡng)'])>0)
        self.assertEqual(len(cycles(np.zeros(100))[0]),0)

    def test_counter_integrity(self):
        self.port.words=np.arange(COUNT,dtype='<u2')
        for _ in range(100):
            self.assertTrue(np.array_equal(self.client.capture((0,0,0,0),lambda _:None).samples(),self.port.words))

    def test_walking_one_and_timeout(self):
        self.port.words=(1 << (np.arange(COUNT)%16)).astype('<u2')
        f=self.client.capture((0,0,0,0),lambda _:None)
        for i in range(16):
            np.testing.assert_array_equal(channel(f.samples(),i),np.arange(COUNT)%16==i)
        self.port.read=lambda n:b''
        with self.assertRaises(TimeoutError): self.client.request(PING,timeout=.01)

    def test_files(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            save_project(p/'s.laproj',self.frame,{'test':1})
            self.assertEqual(open_capture(p/'s.laproj'),(self.frame,{'test':1}))
            for fmt in ['BIN','CSV','VCD']:
                export_file(p/('s.'+fmt.lower()),self.frame,fmt)
            self.assertEqual(open_capture(p/'s.bin')[0].payload,self.frame.payload)
            self.assertEqual(len((p/'s.csv').read_text().splitlines()),COUNT+1)
            self.assertIn('#606814815',(p/'s.vcd').read_text())
            (p/'s.bin').write_bytes(b'bad')
            with self.assertRaises(ValueError): open_capture(p/'s.bin')


def benchmark(minutes):
    q=app.W.QApplication.instance() or app.W.QApplication([])
    q.setStyle('Fusion')
    q.setStyleSheet(app.THEME)
    w=app.Main()
    w.show()
    q.processEvents()
    def wait(pred):
        deadline=time.monotonic()+5
        while not pred():
            q.processEvents()
            time.sleep(.001)
            if time.monotonic()>deadline: raise TimeoutError(w.status.text())
    w.connect_device()
    wait(lambda:w.online)
    times=[]
    parse=[]
    zoom=[]
    pan=[]
    display=[]
    peak=0
    try:
        import psutil
        proc=psutil.Process()
    except ImportError: proc=None
    start=time.monotonic()
    try:
        while len(times)<100 or time.monotonic()-start<minutes*60:
            t=time.perf_counter()
            w.capture()
            wait(lambda:not w.busy)
            assert w.frame and w.frame.ident==len(times)+1
            times.append((time.perf_counter()-t)*1000)
            raw=w.frame.pack()
            t=time.perf_counter()
            f=Parser().feed(raw)[0]
            f.samples()
            parse.append((time.perf_counter()-t)*1000)
            t=time.perf_counter()
            w.display(f,'Mô phỏng')
            q.processEvents()
            w.plot.viewport().repaint()
            display.append((time.perf_counter()-t)*1000)
            t=time.perf_counter()
            w.zoom(.5)
            q.processEvents()
            w.plot.viewport().repaint()
            zoom.append((time.perf_counter()-t)*1000)
            t=time.perf_counter()
            w.plot.getViewBox().translateBy(x=5)
            q.processEvents()
            w.plot.viewport().repaint()
            pan.append((time.perf_counter()-t)*1000)
            w.fit()
            if proc: peak=max(peak,proc.memory_info().rss)
            if minutes: time.sleep(.15)
        s=w.settings()
        app.validate_settings(s)
        w.restore(s)
        for key,values in [('parse',parse),('display',display),('zoom',zoom),('pan',pan),('demo cycle',times)]:
            print(f'{key:12s} p50={np.median(values):.2f} ms, p95={np.percentile(values,95):.2f} ms, max={max(values):.2f} ms')
        print(f'{len(times)} GUI captures, {time.monotonic()-start:.2f} s, peak sampled RSS {peak/1e6:.1f} MB')
    finally:
        w.worker.shutdown()
        wait(lambda:w.worker is None)
        w.close()


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--minutes',type=float,default=0)
    opts=args.parse_args()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    if not result.wasSuccessful(): sys.exit(1)
    benchmark(opts.minutes)
