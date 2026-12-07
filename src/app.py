import csv
import sys
import time
from pathlib import Path
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore as C, QtWidgets as W
from PySide6.QtUiTools import QUiLoader
from serial.tools import list_ports
from navigation import Navigation, sample
from export_dialog import destination, CAPTURE_FORMATS, EVENT_FORMATS
from event_view import columns
from waveform import Activity
from inspect_tools import Inspector, TimeAxis
from device import DeviceThread
from files import open_capture, save_project, export_file
from protocol import COUNT, RATE, NONE
from signals import channel, measure, uart, spi, i2c, pwm

COLORS = ['#55e6af','#4bcac7','#6abbff','#a09aff','#ecae6d','#f48bb0','#a7d778','#f2cd66']*2
US = 1e6/RATE
LAST = (COUNT-1)*US
THEME = """
QWidget{background:#111923;color:#e1eaf2;font:13px 'Segoe UI','DejaVu Sans';}
QGroupBox{font-weight:600;border:1px solid #324252;border-radius:6px;margin-top:9px;padding-top:10px}
QGroupBox::title{subcontrol-origin:margin;left:9px;padding:0 4px}
QPushButton,QComboBox,QLineEdit,QSpinBox{background:#1c2a38;border:1px solid #3a4c5c;border-radius:4px;padding:4px 8px}
QPushButton:hover{background:#2c4051} QPushButton:disabled{color:#73808b}
QPushButton#primary:enabled{background:#70e3af;color:#0c2820;font-weight:700}
QLabel#brand{font-size:22px;font-weight:700;color:#8ae8bd} QStatusBar{color:#b7cdd0}
QTabBar::tab{padding:6px 13px;background:#192433} QTabBar::tab:selected{color:#80efbb;background:#29394a}
QTableView{gridline-color:#344250} QHeaderView::section{background:#263446;color:#d3dfe8;padding:4px}
QSplitter::handle{background:#293747} QMenu::item:selected{background:#304453}
"""


def combo(items):
    w = W.QComboBox()
    w.addItems(list(items))
    return w


def spin(low,high,value):
    w = W.QSpinBox()
    w.setRange(low,high)
    w.setValue(value)
    return w


def button(text,slot):
    w = W.QPushButton(text)
    w.clicked.connect(lambda checked=False: slot())
    return w


def chbox(i=0):
    w = combo(f'CH{x}' for x in range(16))
    w.setCurrentIndex(i)
    return w


class EventModel(C.QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []

    def update_rows(self,rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self,parent=C.QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self,parent=C.QModelIndex()):
        return 0 if parent.isValid() else 5

    def data(self,index,role=C.Qt.DisplayRole):
        if role == C.Qt.DisplayRole and index.isValid():
            item = self.rows[index.row()][index.column()]
            return f'{item*US:.3f}' if index.column()<2 else str(item)

    def headerData(self,i,orientation,role=C.Qt.DisplayRole):
        if role == C.Qt.DisplayRole and orientation == C.Qt.Horizontal:
            return ['Đầu (µs)','Cuối (µs)','Hex / sự kiện','ASCII','Trạng thái'][i]


class Main(W.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('TangScope 0.2 · Logic analyzer')
        self.resize(1280,800)
        ui = QUiLoader().load(str(Path(__file__).with_name('workbench.ui')))
        self.setCentralWidget(ui)
        self.ui = ui
        self.worker = self.frame = None
        self.busy = self.online = self.closing = False
        self.origin = ''
        self.log = W.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(150)
        self.status = W.QLabel('Ngoại tuyến')
        brand = W.QLabel('TangScope')
        brand.setObjectName('brand')
        ui.bar.addWidget(brand)
        ui.bar.addWidget(W.QLabel('Tang Nano 9K   /   GW1NR-9'))
        ui.bar.addStretch()
        self.take = button('Thu bản ghi',self.capture)
        self.take.setObjectName('primary')
        self.repeat = W.QCheckBox('Lặp thu')
        self.repeat.setToolTip('Tự thu bản ghi tiếp theo sau mỗi lần nhận thành công.')
        ui.bar.addWidget(self.repeat)
        self.auto_again=False
        self.abort = button('Hủy thu',self.cancel)
        for w in (button('Mở bản ghi',self.open),button('Lưu / xuất',self.save),self.abort,self.take):
            ui.bar.addWidget(w)
        self.port = combo([])
        self.baud = combo(['115200','230400','460800','921600','1000000','2000000','3000000'])
        self.refresh = button('Quét cổng',self.scan)
        self.link = button('Kết nối',self.connect_device)
        self.group('Thiết bị',[('Nguồn',self.port),('Baud · 8N1',self.baud), (self.refresh,self.link)])
        self.mode = combo(['Thu ngay','Cạnh lên','Cạnh xuống','Pattern'])
        self.trch = chbox()
        self.mask,self.value = W.QLineEdit('FFFF'),W.QLineEdit('0000')
        self.group('Trigger',[('Kiểu',self.mode),('Kênh cạnh',self.trch),('Mask (hex)',self.mask),('Giá trị (hex)',self.value)])
        self.mode.currentIndexChanged.connect(self.controls)
        box=W.QGroupBox('Kênh hiển thị')
        grid=W.QGridLayout(box)
        self.checks=[]
        for i in range(16):
            w=W.QCheckBox(f'CH{i}')
            w.setChecked(True)
            w.setStyleSheet(f'color:{COLORS[i]}')
            grid.addWidget(w,i//4,i%4)
            self.checks.append(w)
            w.toggled.connect(self.visibility)
        grid.addWidget(button('Chọn tất cả',lambda:self.select_channels(True)),4,0,1,2)
        grid.addWidget(button('Xóa tất cả',lambda:self.select_channels(False)),4,2,1,2)
        ui.settings.addWidget(box)
        ui.settings.addStretch()
        ui.mainSplit.setSizes([300,950])
        ui.analysis.setSizes([505,195])
        row=W.QHBoxLayout()
        row.addWidget(W.QLabel('DẠNG SÓNG'))
        self.summary=W.QLabel('16 kênh   ·   27 MSa/s   ·   16.384 mẫu/kênh')
        row.addWidget(self.summary)
        row.addStretch()
        for name,fn in [('−',lambda:self.zoom(2)),('+',lambda:self.zoom(.5)),('Toàn khung',self.fit)]:
            row.addWidget(button(name,fn))
        ui.chartLayout.addLayout(row)
        self.plot=pg.PlotWidget(background='#0c151d',axisItems={'bottom':TimeAxis(orientation='bottom')})
        self.plot.setMouseEnabled(x=True,y=False)
        self.plot.setMenuEnabled(False)
        self.plot.showGrid(x=True,y=True,alpha=.16)
        self.plot.setLabel('bottom','Thời gian từ mẫu đầu',units='µs')
        self.plot.getAxis('bottom').enableAutoSIPrefix(False)
        self.plot.setLimits(xMin=-US,xMax=COUNT*US,minXRange=2*US,maxXRange=(COUNT+1)*US)
        ui.chartLayout.addWidget(self.plot)
        self.traces=[self.plot.plot(pen=pg.mkPen(c,width=1),antialias=False) for c in COLORS]
        self.activity=[Activity() for _ in range(16)]
        for item in self.activity: self.plot.addItem(item)
        self.plot.sigXRangeChanged.connect(self.density)
        self.lines=[]
        for name,pos,color in [('A',20,'#8fe7ef'),('B',120,'#ffc177'),('T',0,'#fb7777')]:
            line=pg.InfiniteLine(pos=pos,angle=90,movable=name!='T',bounds=[0,LAST],label=name,
                                 pen=pg.mkPen(color,style=C.Qt.PenStyle.DashLine))
            self.plot.addItem(line)
            self.lines.append(line)
        self.lines[2].hide()
        self.cursor=W.QLabel()
        ui.chartLayout.addWidget(self.cursor)
        for line in self.lines[:2]:
            line.sigPositionChanged.connect(self.cursor_values)
        self.inspector=Inspector(self)
        self.init_analysis()
        self.nav=Navigation(self)
        self.statusBar().addWidget(self.status,1)
        self.progress=W.QProgressBar()
        self.progress.setMaximumWidth(165)
        self.progress.hide()
        self.statusBar().addPermanentWidget(self.progress)
        self.scan()
        self.controls()
        self.fit()
        self.cursor_values()

        from device import DemoPort
        from protocol import Client
        sample=Client(DemoPort(),460800).capture((1,0,0,0),lambda _:None)
        self.display(sample,'Bản ghi mẫu mô phỏng')
        self.note('Bản ghi mẫu mô phỏng · Chọn nguồn và kết nối để thu bản ghi mới.')

    def group(self,title,rows):
        box=W.QGroupBox(title)
        layout=W.QFormLayout(box)
        for label,w in rows:
            layout.addRow(label,w)
        self.ui.settings.addWidget(box)

    def init_analysis(self):
        page=W.QWidget()
        layout=W.QVBoxLayout(page)
        row=W.QHBoxLayout()
        self.measch,self.ref=chbox(),chbox(1)
        self.glitch=spin(1,COUNT,4)
        for label,w in [('Kênh đo',self.measch),('Chuẩn',self.ref),('Glitch < (mẫu)',self.glitch)]:
            row.addWidget(W.QLabel(label))
            row.addWidget(w)
        row.addStretch()
        layout.addLayout(row)
        self.readout=W.QLabel()
        self.readout.setWordWrap(True)
        layout.addWidget(self.readout)
        layout.addStretch()
        self.ui.tabs.addTab(page,'Phép đo')
        for w in (self.measch,self.ref):
            w.currentIndexChanged.connect(self.metrics)
        self.glitch.valueChanged.connect(self.metrics)
        page=W.QWidget()
        layout=W.QVBoxLayout(page)
        row=W.QHBoxLayout()
        self.proto=combo(['UART','SPI','I²C','PWM'])
        row.addWidget(self.proto)
        self.editor=button('Cấu hình…',self.configure_decoder)
        row.addWidget(self.editor)
        row.addWidget(button('Xuất kết quả',self.save_events))
        self.event_count=W.QLabel()
        row.addWidget(self.event_count)
        row.addStretch()
        layout.addLayout(row)
        self.params={'UART':[2,115200,'None',1,-1],'SPI':[3,4,5,6,0],'I²C':[7,8],'PWM':[0]}
        self.table=W.QTableView()
        self.model=EventModel()
        self.table.setModel(self.model)
        self.table.setColumnWidth(2,235)
        self.table.setColumnWidth(3,160)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectRows)
        self.table.doubleClicked.connect(self.focus_event)
        layout.addWidget(self.table)
        self.ui.tabs.addTab(page,'Giải mã')
        self.ui.tabs.addTab(self.log,'Nhật ký')
        self.proto.currentIndexChanged.connect(self.decode)

    def configure_decoder(self):
        name=self.proto.currentText()
        d=W.QDialog(self)
        d.setWindowTitle('Cấu hình '+name)
        form=W.QFormLayout(d)
        names={'UART':['RX','Baud','Parity','Stop bit','TX (tùy chọn)'],'SPI':['SCLK','MOSI','MISO','CS (active low)','Mode (CPOL/CPHA)'],
               'I²C':['SDA','SCL'],'PWM':['Kênh']}
        widgets=[]
        for label,val in zip(names[name],self.params[name]):
            if label=='Baud': w=spin(1,9_000_000,val)
            elif label=='Parity':
                w=combo(['None','Even','Odd'])
                w.setCurrentText(val)
            elif label=='Stop bit': w=spin(1,2,val)
            elif label.startswith('Mode'): w=spin(0,3,val)
            elif label.startswith('TX'):
                w=combo(['Tắt']+[f'CH{i}' for i in range(16)])
                w.setCurrentIndex(val+1)
            else: w=chbox(val)
            widgets.append(w)
            form.addRow(label,w)
        buttons=W.QDialogButtonBox(W.QDialogButtonBox.Ok|W.QDialogButtonBox.Cancel)
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        form.addRow(buttons)
        if d.exec():
            vals=[]
            for label,w in zip(names[name],widgets):
                if isinstance(w,W.QSpinBox): vals.append(w.value())
                elif label=='Parity': vals.append(w.currentText())
                else: vals.append(w.currentIndex()-int(label.startswith('TX')))
            self.params[name]=vals
            self.decode()

    def note(self,msg):
        self.status.setText(msg)
        self.log.appendPlainText(time.strftime('%H:%M:%S')+'   '+msg)

    def scan(self):
        old=self.port.currentData()
        self.port.clear()
        self.port.addItem('Thiết bị mô phỏng',None)
        for p in list_ports.comports():
            self.port.addItem(p.device+' · '+p.description,p.device)
        self.port.setCurrentIndex(max(0,self.port.findData(old)))

    def controls(self,*_):
        self.take.setEnabled(self.online and not self.busy)
        self.abort.setEnabled(self.busy)
        for w in (self.port,self.baud,self.refresh): w.setEnabled(self.worker is None)
        self.link.setEnabled((self.worker is None or self.online) and not self.busy)
        self.link.setText('Ngắt kết nối' if self.worker else 'Kết nối')
        self.mode.setEnabled(not self.busy)
        self.trch.setEnabled(not self.busy and self.mode.currentIndex() in (1,2))
        for w in (self.mask,self.value): w.setEnabled(not self.busy and self.mode.currentIndex()==3)

    def connect_device(self):
        if self.worker:
            self.repeat.setChecked(False)
            self.worker.shutdown()
            self.online=False
        else:
            self.device_name=self.port.currentText()
            self.worker=DeviceThread(self.port.currentData(),int(self.baud.currentText()))
            self.worker.connected.connect(self.connected)
            self.worker.data.connect(self.received)
            self.worker.status.connect(self.note)
            self.worker.progress.connect(self.progress.setValue)
            self.worker.failed.connect(self.failure)
            self.worker.idle.connect(self.idle)
            self.worker.finished.connect(self.disconnected)
            self.worker.start()
            self.note('Đang kết nối · '+self.device_name)
        self.controls()

    def connected(self,info):
        self.online=True
        self.note('Đã kết nối · '+info)
        self.controls()

    def disconnected(self):
        self.worker.deleteLater()
        self.worker=None
        self.online=self.busy=False
        self.note('Đã ngắt kết nối · '+self.status.text())
        self.controls()
        if self.closing: self.close()

    def capture(self):
        try:
            mask,value=(int(w.text(),16) for w in (self.mask,self.value)) if self.mode.currentIndex()==3 else (0,0)
            if not (0<=mask<=65535 and 0<=value<=65535): raise ValueError()
        except ValueError:
            self.note('Mask và giá trị cần nằm trong 0000…FFFF.')
            return
        self.auto_again=False
        self.busy=True
        self.progress.setValue(0)
        self.progress.show()
        self.controls()
        self.worker.cancel.clear()
        self.worker.jobs.put((self.mode.currentIndex(),self.trch.currentIndex(),mask,value))

    def failure(self,message):
        self.auto_again=False
        self.repeat.setChecked(False)
        self.note(message)

    def cancel(self):
        self.auto_again=False
        self.repeat.setChecked(False)
        self.worker.cancel.set()

    def idle(self):
        self.progress.hide()
        self.busy=False
        self.controls()

        if self.auto_again and self.repeat.isChecked() and not self.closing:
            C.QTimer.singleShot(80,self.next_capture)

    def next_capture(self):
        if self.online and not self.busy and self.repeat.isChecked() and not self.closing:
            self.capture()

    def received(self,frame):
        self.auto_again=True
        self.display(frame,self.device_name)
        self.note(f'{self.device_name} · ID {frame.ident} · 32.768 byte · CRC32 hợp lệ')

    def display(self,frame,origin):
        self.inspector.clear()
        self.frame,self.origin=frame,origin
        self.bits=[channel(frame.samples(),i) for i in range(16)]
        for item in self.activity: item.key=None
        for trace in self.traces: trace.sample_key=None
        self.xy=[]
        for bit in self.bits:
            t=np.r_[0,np.flatnonzero(np.diff(bit))+1,COUNT]
            x=np.repeat(t,2)[1:-1]*US
            y=np.repeat(bit[t[:-1]],2)*.65
            self.xy.append((x,y))
        self.visibility()
        trigger=self.lines[2]
        trigger.setVisible(frame.trigger!=NONE)
        if frame.trigger!=NONE: trigger.setValue(frame.trigger*US)
        self.metrics()
        self.decode()
        self.cursor_values()

    def select_channels(self,checked):
        for box in self.checks:
            with C.QSignalBlocker(box):
                box.setChecked(checked)
        self.visibility()

    def visibility(self,*_):
        ids=[i for i,w in enumerate(self.checks) if w.isChecked()]
        for i,line in enumerate(self.traces):
            line.setVisible(i in ids)
        ticks=[]
        for level,i in enumerate(reversed(ids)):
            ticks.append((level+.3,self.inspector.names[i]))

        self.plot.getAxis('left').setTicks([ticks])
        self.plot.setYRange(-.15,max(.9,len(ids)-.1),padding=0)
        self.density()

    def density(self,*_):
        if not self.frame or not hasattr(self,'xy'): return
        left,right=self.plot.viewRange()[0]
        pixel_samples=(right-left)/US/max(1,self.plot.getViewBox().width())
        step=min(COUNT,2**max(0,int(np.floor(np.log2(max(1,pixel_samples))))))
        enabled=[i for i,box in enumerate(self.checks) if box.isChecked()]
        for i,(trace,activity) in enumerate(zip(self.traces,self.activity)):
            if i not in enabled:
                trace.hide()
                activity.hide()
                continue
            level=len(enabled)-1-enabled.index(i)
            x,y=self.xy[i]
            dense=step>=2 and len(x)*pixel_samples>4*COUNT
            activity.setVisible(dense)
            trace.setVisible(not dense)
            if dense:
                activity.render(self.bits[i],level,step,self.inspector.colors[i])
            elif getattr(trace,'sample_key',None)!=(id(x),level):
                trace.setData(x,y+level)
                trace.sample_key=(id(x),level)

    def fit(self):
        self.plot.setXRange(0,COUNT*US,padding=0)

    def zoom(self,factor):
        self.plot.getViewBox().scaleBy((factor,1))

    def cursor_values(self,*_):
        a,b=[max(0,min(COUNT-1,round(line.value()/US))) for line in self.lines[:2]]
        delta=(b-a)*US
        inv=f'{1e3/abs(delta):.3f} kHz' if delta else '—'
        words=self.frame.samples() if self.frame else None
        state=f'   ·   0x{words[a]:04X} / 0x{words[b]:04X}' if words is not None else ''
        if words is not None:
            mask=self.inspector.busmask
            val=int(words[a]) & mask
            state+=f'   ·   Bus A  {val:04X}h / {val:016b}b'
        self.cursor.setText(f'A  {a*US:.3f} µs     B  {b*US:.3f} µs     Δt  {delta:.3f} µs     1/|Δt|  {inv}'+state)

    def metrics(self,*_):
        if self.frame:
            from html import escape
            rows=measure(self.frame.samples(),self.measch.currentIndex(),self.ref.currentIndex(),self.glitch.value())
            self.readout.setText('　 ·　 '.join(f'{escape(k)} <b>{v}</b>' for k,v in rows.items()))

    def decode(self,*_):
        if not self.frame: return
        name=self.proto.currentText()
        p=self.params[name]
        b=self.bits
        if name=='UART':
            rows=[(s,e,'RX '+v) for s,e,v in uart(b[p[0]],*p[1:4])]
            if p[4]>=0: rows.extend((s,e,'TX '+v) for s,e,v in uart(b[p[4]],*p[1:4]))
            rows.sort()
        elif name=='SPI': rows=list(spi(*(b[i] for i in p[:4]),p[4]))
        elif name=='I²C': rows=list(i2c(b[p[0]],b[p[1]]))
        else: rows=list(pwm(b[p[0]]))
        self.model.update_rows([(s,e,v,*columns(name,v)) for s,e,v in rows])
        self.event_count.setText(f'{len(rows)} sự kiện')

    def focus_event(self,index):
        a,b=self.model.rows[index.row()][:2]
        self.lines[0].setValue(a*US)
        self.lines[1].setValue(b*US)
        self.plot.setXRange(a*US,max(a+2,b)*US,padding=.15)

    def settings(self):
        return {'visible':[w.isChecked() for w in self.checks],'decoder':self.params,'protocol':self.proto.currentText(),
                'cursors':[line.value() for line in self.lines[:2]],'view':self.plot.viewRange()[0],
                'trigger':[self.mode.currentIndex(),self.trch.currentIndex(),self.mask.text(),self.value.text()],
                'measure':[self.measch.currentIndex(),self.ref.currentIndex(),self.glitch.value()],
                'names':self.inspector.names,'colors':self.inspector.colors,'unit':self.plot.getAxis('bottom').unit,
                'marks':[[n,name] for n,name,_ in self.inspector.marks],'bus':self.inspector.busmask,
                'source':self.origin,'baud':self.baud.currentText()}

    def restore(self,s):
        if not s: return
        self.inspector.names=s['names']
        self.inspector.colors=s['colors']
        self.inspector.busmask=s['bus']
        self.inspector.apply()
        self.inspector.set_unit(s['unit'])
        for n,name in s['marks']: self.inspector.mark(n,name)
        for w,v in zip(self.checks,s['visible']): w.setChecked(v)
        self.params=s['decoder']
        self.proto.setCurrentText(s['protocol'])
        m,c,mask,value=s['trigger']
        self.mode.setCurrentIndex(m)
        self.trch.setCurrentIndex(c)
        self.mask.setText(mask)
        self.value.setText(value)
        a,b,g=s['measure']
        self.measch.setCurrentIndex(a)
        self.ref.setCurrentIndex(b)
        self.glitch.setValue(g)
        if not self.worker: self.baud.setCurrentText(s['baud'])
        for line,v in zip(self.lines,s['cursors']): line.setValue(sample(v)*US)
        self.plot.setXRange(*s['view'],padding=0)
        self.decode()

    def open(self):
        if self.busy:
            self.note('Hãy hủy hoặc đợi lượt thu hiện tại trước khi mở tệp.')
            return
        path,_=W.QFileDialog.getOpenFileName(self,'Mở bản ghi','','Bản ghi (*.laproj *.bin)')
        if path:
            try:
                frame,s=open_capture(path)
                if s: validate_settings(s)
                self.display(frame,s.get('source',Path(path).name))
                self.fit()
                self.restore(s)
                self.note('Đã mở '+path)
            except Exception as exc: self.note('Lỗi mở tệp · '+str(exc))

    def save(self):
        if not self.frame:
            self.note('Cần thu hoặc mở bản ghi trước khi xuất.')
            return
        path,ext=destination(self,'Lưu / xuất bản ghi',CAPTURE_FORMATS)
        if path:
            try:
                if ext=='laproj': save_project(path,self.frame,self.settings())
                elif ext=='png':
                    if not self.plot.grab().save(path,'PNG'): raise OSError(path)
                else: export_file(path,self.frame,ext.upper())
                self.note('Đã lưu '+path)
            except Exception as exc: self.note('Lỗi ghi tệp · '+str(exc))

    def save_events(self):
        if not self.frame: return
        path,ext=destination(self,'Xuất bảng giải mã',EVENT_FORMATS)
        if not path: return
        try:
            with open(path,'w',encoding='utf-8-sig',newline='') as f:
                writer=csv.writer(f,delimiter=',' if ext=='csv' else '\t')
                writer.writerow(['start_sample','end_sample','start_us','end_us','protocol','event','ascii','status'])
                for s,e,v,ascii_text,status in self.model.rows:
                    writer.writerow([s,e,s*US,e*US,self.proto.currentText(),v,ascii_text,status])
            self.note('Đã lưu '+path)
        except OSError as exc: self.note(str(exc))

    def closeEvent(self,event):
        if self.worker:
            self.closing=True
            self.worker.shutdown()
            event.ignore()
        else: event.accept()


def validate_settings(s):
    def integer(v,a,b): return type(v) is int and a<=v<=b
    try:
        d=s['decoder']
        u,spi_cfg,i,pwm_cfg=[d[key] for key in ('UART','SPI','I²C','PWM')]
        t=s['trigger']
        m=s['measure']
        ok=(len(s['visible'])==16 and all(type(v) is bool for v in s['visible'])
            and s['protocol'] in ('UART','SPI','I²C','PWM') and len(u)==5 and len(spi_cfg)==5
            and len(i)==2 and len(pwm_cfg)==1 and all(integer(v,0,15) for v in [u[0],*spi_cfg[:4],*i,*pwm_cfg])
            and integer(u[1],1,9000000) and u[2] in ('None','Even','Odd') and integer(u[3],1,2)
            and integer(u[4],-1,15) and integer(spi_cfg[4],0,3)
            and len(t)==4 and integer(t[0],0,3) and integer(t[1],0,15) and all(isinstance(v,str) for v in t[2:])
            and len(m)==3 and all(integer(v,0,15) for v in m[:2]) and integer(m[2],1,COUNT)
            and all(len(s[k])==2 and all(isinstance(v,(int,float)) and np.isfinite(v) for v in s[k]) for k in ('view','cursors'))
            and s['view'][0]<s['view'][1] and isinstance(s['baud'],str) and isinstance(s['source'],str))
        import re
        ok=ok and (len(s['names'])==len(s['colors'])==16 and all(isinstance(x,str) and 0<len(x)<=24 for x in s['names'])
                   and all(re.fullmatch(r'#[a-fA-F0-9]{6}',x) for x in s['colors'])
                   and s['unit'] in ('ns','µs','ms') and integer(s['bus'],1,65535)
                   and len(s['marks'])<=10000 and all(integer(n,0,COUNT-1) and isinstance(name,str) and len(name)<=32 for n,name in s['marks']))
        if not ok: raise ValueError()
    except (ValueError,KeyError,TypeError,IndexError):
        raise ValueError('Cấu hình LA Project không hợp lệ.') from None


if __name__=='__main__':
    app=W.QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setStyleSheet(THEME)
    window=Main()
    window.show()
    sys.exit(app.exec())
