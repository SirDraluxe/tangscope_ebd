from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
import numpy as np
import pyqtgraph as pg
from protocol import COUNT,RATE

US=1e6/RATE


class TimeAxis(pg.AxisItem):
    unit='µs'

    def tickStrings(self,values,scale,spacing):
        factor={'ns':1000,'µs':1,'ms':.001}[self.unit]
        return [f'{v*factor:.7g}' for v in values]


class Inspector:
    def __init__(self,window):
        self.window=window
        self.names=[f'CH{i}' for i in range(16)]
        self.colors=[line.opts['pen'].color().name() for line in window.traces]
        self.marks=[]
        for i,w in enumerate(window.checks):
            w.setToolTip('Chuột phải để đặt tên hoặc đổi màu kênh.')
            w.setContextMenuPolicy(C.Qt.CustomContextMenu)
            w.customContextMenuRequested.connect(lambda _,i=i:self.edit(i))
        menu=window.menuBar().addMenu('Phân tích')
        for label,fn in [('Tìm giá trị bus…',self.search),('Đặt mốc tại A…',self.add_mark),
                         ('Xóa các mốc',self.clear),('Tới trigger',self.goto_trigger)]:
            menu.addAction(label,fn)
        units=menu.addMenu('Đơn vị trục thời gian')
        for unit in ('ns','µs','ms'):
            units.addAction(unit,lambda checked=False,u=unit:self.set_unit(u))
        self.busmask=65535

    def edit(self,i):
        w=self.window
        menu=W.QMenu(w)
        label=menu.addAction('Đổi tên…')
        color=menu.addAction('Đổi màu…')
        action=menu.exec(G.QCursor.pos())
        if action==label:
            name,ok=W.QInputDialog.getText(w,'Tên kênh',f'CH{i}',text=self.names[i])
            if ok and name.strip(): self.names[i]=name.strip()[:24]
        elif action==color:
            c=W.QColorDialog.getColor(G.QColor(self.colors[i]),w)
            if c.isValid(): self.colors[i]=c.name()
        self.apply()

    def apply(self):
        w=self.window
        for i,box in enumerate(w.checks):
            box.setToolTip(f'CH{i} · {self.names[i]} · Chuột phải để chỉnh sửa')
            box.setStyleSheet('color:'+self.colors[i])
            w.traces[i].setPen(pg.mkPen(self.colors[i],width=1))
        w.visibility()

    def set_unit(self,u):
        axis=self.window.plot.getAxis('bottom')
        axis.unit=u
        axis.setLabel('Thời gian từ mẫu đầu ('+u+')',units='')
        axis.picture=None
        axis.update()

    def search(self):
        w=self.window
        if not w.frame: return
        text,ok=W.QInputDialog.getText(w,'Tìm bus','Mask / giá trị (hex) · tìm tiếp từ A',text=f'{self.busmask:04X}/0000')
        if not ok: return
        try:
            mask,val=[int(part,16) for part in text.split('/')]
            if not (0<mask<=65535 and 0<=val<=65535): raise ValueError()
        except ValueError:
            w.note('Nhập mask khác 0 và giá trị 16 bit, ví dụ 00FF/0054.')
            return
        self.busmask=mask
        hits=np.flatnonzero((w.frame.samples()&mask)==(val&mask))
        w.cursor_values()
        if not len(hits):
            w.note('Không tìm thấy giá trị trong bản ghi.')
            return
        n=round(w.lines[0].value()/US)
        pos=int(hits[np.searchsorted(hits,n+1)%len(hits)])
        self.goto(pos)
        w.note(f'Bus 0x{mask:04X} · {len(hits)} mẫu khớp · mẫu {pos}')

    def goto(self,index):
        w=self.window
        pos=index*US
        w.lines[0].setValue(pos)
        left,right=w.plot.viewRange()[0]
        if not left<=pos<=right:
            w.plot.setXRange(pos-(right-left)/2,pos+(right-left)/2,padding=0)

    def goto_trigger(self):
        if self.window.frame and self.window.frame.trigger<COUNT: self.goto(self.window.frame.trigger)

    def mark(self,n,name):
        line=pg.InfiniteLine(pos=n*US,angle=90,label=name.replace('{','{{').replace('}','}}'),
                             labelOpts={'position':.83},pen=pg.mkPen('#e5c28f',style=C.Qt.DotLine))
        self.window.plot.addItem(line)
        self.marks.append((n,name,line))
        self.window.nav.append(n,name)

    def add_mark(self):
        if not self.window.frame: return
        name,ok=W.QInputDialog.getText(self.window,'Đánh dấu tại A','Tên mốc')
        if ok and name.strip(): self.mark(round(self.window.lines[0].value()/US),name.strip()[:32])

    def clear(self):
        for n,name,line in self.marks: self.window.plot.removeItem(line)
        self.marks.clear()
        if self.window.nav.table.rowCount(): self.window.nav.table.setRowCount(0)
