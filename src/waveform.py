"""Draw dense activity as contiguous envelopes at the resolution of the screen."""
import numpy as np
from PySide6 import QtGui as G, QtWidgets as W
import pyqtgraph as pg
from protocol import COUNT,RATE

US=1e6/RATE


class Activity(W.QGraphicsPathItem):
    def __init__(self):
        super().__init__()
        self.key=None
        self.setZValue(1)

    def render(self,bits,level,step,color):
        key=(id(bits),level,step,color)
        if self.key==key: return
        self.key=key
        bins=bits.reshape(-1,step)
        low,high=bins.min(axis=1),bins.max(axis=1)
        states=np.where(low==high,low,2)
        boundaries=np.r_[0,np.flatnonzero(np.diff(states))+1,len(states)]
        path=G.QPainterPath()
        for a,b in zip(boundaries[:-1],boundaries[1:]):
            x=a*step*US
            end=b*step*US
            if states[a]==2:
                path.addRect(x,level,end-x,.65)
            else:
                y=level+.65*states[a]
                path.moveTo(x,y)
                path.lineTo(end,y)
                if b<len(states) and states[b]!=2:
                    path.lineTo(end,level+.65*states[b])
        self.setPath(path)
        self.setPen(pg.mkPen(color,width=1))
        fill=G.QColor(color)
        fill.setAlpha(100)
        self.setBrush(fill)
