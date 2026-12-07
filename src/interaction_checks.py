"""Regression checks for the 0.2 waveform tools, old projects and export flows."""
import csv
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from PySide6 import QtCore as C, QtWidgets as W, QtTest as T
from app import Main, US, COUNT, validate_settings
from event_view import columns
from export_dialog import destination, CAPTURE_FORMATS
from files import save_project,open_capture


class Interactions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.w=Main()
        self.w.show()
        self.q.processEvents()
        self.nav=self.w.nav

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        self.q.processEvents()

    def test_channel_buttons(self):
        for name,expected in [('Xóa tất cả',0),('Chọn tất cả',16)]:
            next(b for b in self.w.findChildren(W.QPushButton) if b.text()==name).click()
            self.assertEqual(sum(b.isChecked() for b in self.w.checks),expected)
            if not expected:
                self.w.checks[11].click()
                self.assertEqual(self.w.plot.getAxis('left')._tickLevels[0],[(.3,'CH11')])

    def test_time_and_scroll(self):
        self.w.plot.setXRange(0,10,padding=0)
        editor=self.nav.editors[1]
        editor.setFocus()
        editor.selectAll()
        T.QTest.keyClicks(editor,'480')
        T.QTest.keyClick(editor,C.Qt.Key_Return)
        self.assertAlmostEqual(self.w.lines[1].value(),480)
        self.assertLessEqual(self.w.plot.viewRange()[0][0],480)
        self.assertGreaterEqual(self.w.plot.viewRange()[0][1],480)
        self.nav.scroll.setValue(2700)
        a,b=self.w.plot.viewRange()[0]
        self.assertAlmostEqual(a,100)
        self.assertAlmostEqual(b-a,10)
        self.assertAlmostEqual(self.w.lines[1].value(),480)
        self.nav.fit_pair()
        self.assertLess(self.w.plot.viewRange()[0][0],20)
        self.assertGreater(self.w.plot.viewRange()[0][1],480)
        self.nav.place(0,COUNT-1)
        self.assertAlmostEqual(self.nav.editors[0].value(),(COUNT-1)*US,places=5)
        self.w.fit()
        self.assertFalse(self.nav.scroll.isEnabled())

    def test_plot_menu(self):
        view=self.w.plot.getViewBox()
        point=self.w.plot.mapFromScene(view.mapViewToScene(C.QPointF(400,7.5)))
        target=round(view.mapSceneToView(self.w.plot.mapToScene(point)).x()/US)
        for option in ['Đặt B tại đây','Thêm mốc tại đây…']:
            chosen=[]
            def choose():
                menu=self.q.activePopupWidget()
                if isinstance(menu,W.QMenu):
                    action=next(a for a in menu.actions() if a.text()==option)
                    chosen.append(True)
                    T.QTest.mouseClick(menu,C.Qt.LeftButton,pos=menu.actionGeometry(action).center())
            C.QTimer.singleShot(40,choose)
            with patch.object(W.QInputDialog,'getText',return_value=('Mốc thử',True)):
                T.QTest.mouseClick(self.w.plot.viewport(),C.Qt.RightButton,pos=point)
                T.QTest.qWait(60)
            self.assertTrue(chosen)
        self.assertEqual(round(self.w.lines[1].value()/US),target)
        self.assertEqual(self.w.inspector.marks[0][:2],(target,'Mốc thử'))

    def test_marker_measure_restore(self):
        self.w.inspector.mark(1100,'Sau')
        self.w.inspector.mark(100,'Trước')
        self.nav.table.selectAll()
        self.nav.measure_pair()
        self.assertEqual([round(x.value()/US) for x in self.w.lines[:2]],[100,1100])
        self.nav.table.selectRow(0)
        with patch.object(W.QInputDialog,'getText',return_value=('M{2}',True)):
            self.nav.rename()
        s=self.w.settings()
        validate_settings(s)
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'record.laproj'
            save_project(p,self.w.frame,s)
            frame,settings=open_capture(p)
            self.w.display(frame,'file')
            self.w.restore(settings)
        self.assertEqual(self.nav.table.item(0,0).text(),'M{2}')
        self.nav.table.selectRow(1)
        self.nav.delete_selected()
        self.assertEqual(len(self.w.inspector.marks),1)
        self.assertEqual(self.nav.table.rowCount(),1)

    def test_decoder_export(self):
        self.assertEqual(''.join(r[3] for r in self.w.model.rows),'TANG')
        self.assertTrue(all(r[4]=='OK' for r in self.w.model.rows))
        for proto,label,expected in [
            ('UART','RX 0x0A parity, stop',('<LF>','ERROR · parity, stop')),
            ('UART','TX Khung thiếu',('—','INCOMPLETE')),
            ('SPI','MOSI 0x41 · MISO 0x80',('MOSI A · MISO —','OK')),
            ('SPI','Từ thiếu (6/8 bit)',('—','INCOMPLETE')),
            ('I²C','Địa chỉ 0x50 W · ACK',('—','ACK')),
            ('I²C','0x34 · NACK',('4','NACK')),
            ('I²C','START',('—','INFO')),
            ('PWM','100 kHz',('—','OK'))]:
            self.assertEqual(columns(proto,label),expected)
        with tempfile.TemporaryDirectory() as folder:
            for ext in ['txt','csv']:
                path=Path(folder)/('events.'+ext)
                with patch('app.destination',return_value=(str(path),ext)): self.w.save_events()
                with path.open(encoding='utf-8-sig') as f:
                    rows=list(csv.reader(f,delimiter=',' if ext=='csv' else '\t'))
                self.assertEqual(rows[0][-2:],['ascii','status'])
                self.assertEqual(rows[1][-2:],['T','OK'])
            for ext,_,_ in CAPTURE_FORMATS:
                path=Path(folder)/('record.'+ext)
                with patch('app.destination',return_value=(str(path),ext)): self.w.save()
                self.assertGreater(path.stat().st_size,0)

    def test_format_picker(self):
        found=[]
        def inspect():
            dlg=self.q.activeModalWidget()
            options=dlg.findChild(W.QListWidget)
            found.extend(options.item(i).text() for i in range(options.count()))
            dlg.reject()
        C.QTimer.singleShot(0,inspect)
        self.assertEqual(destination(self.w,'Xuất',CAPTURE_FORMATS),(None,None))
        self.assertEqual(len(found),5)
        self.assertIn('(.png)',found[-1])


if __name__=='__main__': unittest.main(verbosity=2)
