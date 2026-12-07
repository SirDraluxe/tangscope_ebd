"""Sample-aligned waveform navigation and marker measurements."""
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from protocol import RATE, COUNT

US = 1e6 / RATE


def sample(t):
    return max(0, min(COUNT-1, round(t/US)))


class Navigation:
    def __init__(self,w):
        self.w=w
        self.scroll=W.QScrollBar(C.Qt.Horizontal)
        self.scroll.setStyleSheet("""
            QScrollBar:horizontal {background:#1a2936; height:12px; border-radius:5px;}
            QScrollBar::handle:horizontal {background:#718da0; min-width:20px; border-radius:5px;}
            QScrollBar::handle:horizontal:disabled {background:#354755;}
            QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {width:0;}
            QScrollBar::add-page:horizontal,QScrollBar::sub-page:horizontal {background:transparent;}
        """)
        self.scroll.setToolTip('Dịch vùng thời gian đang xem')
        w.ui.chartLayout.insertWidget(w.ui.chartLayout.indexOf(w.cursor),self.scroll)
        self.scroll.valueChanged.connect(self.pan)
        w.plot.sigXRangeChanged.connect(self.sync_scroll)
        row=W.QHBoxLayout()
        self.editors=[]
        for i,name in enumerate(('A','B')):
            row.addWidget(W.QLabel(name))
            editor=W.QDoubleSpinBox()
            editor.setDecimals(6)
            editor.setRange(0,(COUNT-1)*US)
            editor.setSuffix(' µs')
            editor.setKeyboardTracking(False)
            editor.setSingleStep(US)
            editor.setValue(w.lines[i].value())
            editor.setToolTip('Nhập thời gian rồi nhấn Enter; ↑/↓ dịch một mẫu.')
            row.addWidget(editor)
            self.editors.append(editor)
            editor.valueChanged.connect(lambda v,i=i:self.place(i,sample(v)))
            editor.editingFinished.connect(lambda i=i:self.place(i,sample(self.editors[i].value())))
            w.lines[i].sigPositionChanged.connect(lambda _,i=i:self.sync_editor(i))
            w.lines[i].sigPositionChangeFinished.connect(lambda _,i=i:self.place(i,sample(w.lines[i].value())))
            locate=W.QPushButton('Tới '+name)
            locate.clicked.connect(lambda _,i=i:self.reveal(sample(w.lines[i].value())))
            row.addWidget(locate)
        self.both=W.QPushButton('Xem A–B')
        self.both.clicked.connect(self.fit_pair)
        row.addWidget(self.both)
        row.addStretch()
        w.ui.chartLayout.insertLayout(w.ui.chartLayout.indexOf(w.cursor),row)
        w.plot.setToolTip('Chuột phải để đặt A, B hoặc thêm mốc tại mẫu đang trỏ.')
        w.plot.scene().sigMouseClicked.connect(self.clicked)
        self.sync_scroll()
        self.marker_tab()

    def sync_scroll(self,*_):
        left,right=self.w.plot.viewRange()[0]
        page=max(1,round((right-left)/US))
        with C.QSignalBlocker(self.scroll):
            self.scroll.setRange(0,max(0,COUNT-page))
            self.scroll.setPageStep(page)
            self.scroll.setValue(round(left/US))
            self.scroll.setEnabled(page<COUNT)

    def pan(self,start):
        left,right=self.w.plot.viewRange()[0]
        self.w.plot.setXRange(start*US,start*US+right-left,padding=0)

    def sync_editor(self,i):
        with C.QSignalBlocker(self.editors[i]):
            self.editors[i].setValue(sample(self.w.lines[i].value())*US)

    def reveal(self,n):
        left,right=self.w.plot.viewRange()[0]
        t=n*US
        if not left<t<right:
            span=right-left
            self.w.plot.setXRange(t-span/2,t+span/2,padding=0)

    def place(self,i,n):
        self.w.lines[i].setValue(n*US)
        self.sync_editor(i)
        self.reveal(n)

    def fit_pair(self):
        a,b=sorted(sample(line.value()) for line in self.w.lines[:2])
        self.w.plot.setXRange((a-1)*US,(b+1)*US,padding=.06)

    def clicked(self,event):
        view=self.w.plot.getViewBox()
        if event.button()!=C.Qt.RightButton or not view.sceneBoundingRect().contains(event.scenePos()):
            return
        n=sample(view.mapSceneToView(event.scenePos()).x())
        event.accept()
        menu=W.QMenu(self.w)
        menu.addSection(f'Mẫu {n} · {n*US:.6f} µs')
        menu.addAction('Đặt A tại đây',lambda:self.place(0,n))
        menu.addAction('Đặt B tại đây',lambda:self.place(1,n))
        menu.addAction('Thêm mốc tại đây…',lambda:self.new_mark(n))
        menu.exec(event.screenPos().toPoint())

    def new_mark(self,n):
        name,ok=W.QInputDialog.getText(self.w,'Thêm mốc',f'Tên mốc tại mẫu {n}',text=f'M{len(self.w.inspector.marks)+1}')
        if ok and name.strip():
            self.w.inspector.mark(n,name.strip()[:32])

    def marker_tab(self):
        page=W.QWidget()
        layout=W.QVBoxLayout(page)
        row=W.QHBoxLayout()
        self.actions=[]
        for label,fn in [('Tới mốc',self.goto_mark),('Gán A',lambda:self.assign(0)),
                         ('Gán B',lambda:self.assign(1)),('Đo giữa hai mốc',self.measure_pair),
                         ('Đổi tên',self.rename),('Xóa mốc',self.delete_selected)]:
            b=W.QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
            self.actions.append(b)
        row.addStretch()
        layout.addLayout(row)
        self.table=W.QTableWidget(0,3)
        self.table.setHorizontalHeaderLabels(['Tên mốc','Mẫu','Thời gian (µs)'])
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setToolTip('Ctrl + nhấp để chọn hai mốc đo. Nhấp đúp để tới mốc.')
        self.table.itemSelectionChanged.connect(self.enabled)
        self.table.doubleClicked.connect(self.goto_mark)
        layout.addWidget(self.table)
        self.w.ui.tabs.addTab(page,'Mốc thời gian')
        self.enabled()

    def selected(self):
        return sorted(index.row() for index in self.table.selectionModel().selectedRows())

    def enabled(self):
        rows=self.selected()
        for r,(_,_,line) in enumerate(self.w.inspector.marks):
            pen=G.QPen(line.pen)
            pen.setWidth(2 if r in rows else 1)
            if pen.width()!=line.pen.width(): line.setPen(pen)
        n=len(rows)
        for b,state in zip(self.actions,[n==1,n==1,n==1,n==2,n==1,n>0]):
            b.setEnabled(state)

    def append(self,n,name):
        r=self.table.rowCount()
        self.table.insertRow(r)
        for col,value in enumerate((name,str(n),f'{n*US:.6f}')):
            self.table.setItem(r,col,W.QTableWidgetItem(value))

    def assign(self,i):
        sel=self.selected()
        if len(sel)==1:self.place(i,self.w.inspector.marks[sel[0]][0])

    def goto_mark(self,*_):
        sel=self.selected()
        if len(sel)==1:self.reveal(self.w.inspector.marks[sel[0]][0])

    def measure_pair(self):
        sel=self.selected()
        if len(sel)!=2:return
        a,b=sorted(self.w.inspector.marks[r][0] for r in sel)
        self.place(0,a)
        self.place(1,b)
        self.fit_pair()
        self.w.note(f'Hai mốc cách nhau {b-a} mẫu · {(b-a)*US:.6f} µs')

    def rename(self):
        sel=self.selected()
        if len(sel)!=1:return
        r=sel[0]
        n,old,line=self.w.inspector.marks[r]
        text,ok=W.QInputDialog.getText(self.w,'Đổi tên mốc','Tên mốc',text=old)
        if ok and text.strip():
            name=text.strip()[:32]
            line.label.setFormat(name.replace('{','{{').replace('}','}}'))
            self.w.inspector.marks[r]=(n,name,line)
            self.table.item(r,0).setText(name)

    def delete_selected(self):
        for r in reversed(self.selected()):
            _,_,line=self.w.inspector.marks.pop(r)
            self.w.plot.removeItem(line)
            self.table.removeRow(r)
