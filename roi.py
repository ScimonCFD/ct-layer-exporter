"""Bounded whole-layer overview and explicit specimen-region selection."""
import csv
import random
from pathlib import Path
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib.widgets import RectangleSelector
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QPushButton
from localized_widgets import QLabel
from i18n import translate
from engine import Cancelled


def log_overview(logs, layer, cancel=lambda:False, limit=80000):
    """Scan every laser-on record; retain a deterministic reservoir for display."""
    source=Path(logs)/('Packet data for layer %d, laser 4.txt'%layer)
    points=[];count=0;rng=random.Random(0)
    bounds=[float('inf'),float('-inf'),float('inf'),float('-inf')]
    with source.open(newline='',encoding='utf-8-sig') as f:
        for i,row in enumerate(csv.DictReader(f,delimiter='\t')):
            if i%10000==0 and cancel():raise Cancelled()
            if not float(row['Demand laser power (mean)'])>0:continue
            x,y=float(row['Demand X']),float(row['Demand Y'])
            if not np.isfinite(x) or not np.isfinite(y):continue
            count+=1
            bounds=[min(bounds[0],x),max(bounds[1],x),min(bounds[2],y),max(bounds[3],y)]
            if len(points)<limit:points.append((x,y))
            else:
                j=rng.randrange(count)
                if j<limit:points[j]=(x,y)
    if not count:raise ValueError('Sin puntos con láser encendido en esta capa.')
    return {'points':np.asarray(points),'count':count,'bounds':bounds,'source':str(source),'layer':layer}


class RoiDialog(QDialog):
    def __init__(self, overview, parent=None):
        super().__init__(parent)
        self.setWindowTitle(translate('Elegir la muestra en el log'));self.resize(1000,750)
        self.roi=None
        layout=QVBoxLayout(self)
        note=QLabel('ROI = región de interés: el rectángulo que delimita su muestra en los puntos del log. Arrastre para dibujarlo. Puede ampliar con la barra de herramientas; desactive zoom/pan antes de seleccionar. La selección es visual y no identifica la muestra automáticamente.')
        note.setWordWrap(True);note.setMaximumHeight(80);layout.addWidget(note)
        note=QLabel('Capa %d · %d puntos totales · %d puntos mostrados'%(overview['layer'],overview['count'],len(overview['points'])));layout.addWidget(note)
        figure=Figure();self.canvas=FigureCanvasQTAgg(figure)
        self.toolbar=NavigationToolbar2QT(self.canvas,self);layout.addWidget(self.toolbar);layout.addWidget(self.canvas,1)
        self.axes=figure.add_subplot(111)
        xy=overview['points'];self.axes.scatter(xy[:,0],xy[:,1],s=.5,alpha=.5)
        self.axes.set_aspect('equal',adjustable='box')
        self.axes.set_xlabel(translate('Máquina X (mm)'));self.axes.set_ylabel(translate('Máquina Y (mm)'))
        xmin,xmax,ymin,ymax=overview['bounds'];pad=max(xmax-xmin,ymax-ymin,1)*.025
        self.axes.set_xlim(xmin-pad,xmax+pad);self.axes.set_ylim(ymin-pad,ymax+pad)
        self.selector=RectangleSelector(self.axes,self.selected,button=[1],useblit=False,minspanx=3,minspany=3,spancoords='pixels',interactive=True)
        for action in self.toolbar.actions():
            action.triggered.connect(lambda checked=False:self.selector.set_active(not bool(self.toolbar.mode)))
        self.selection=QLabel('Seleccione una región.');layout.addWidget(self.selection)
        row=QHBoxLayout();self.use=QPushButton(translate('Usar esta región para la muestra'));self.use.setEnabled(False);self.use.clicked.connect(self.accept)
        cancel=QPushButton(translate('Cancelar'));cancel.clicked.connect(self.reject);row.addWidget(self.use);row.addWidget(cancel);layout.addLayout(row)
        self.canvas.draw()

    def selected(self,start,end):
        if self.toolbar.mode or any(v is None for v in [start.xdata,end.xdata,start.ydata,end.ydata]):return
        xmin,xmax=sorted([start.xdata,end.xdata]);ymin,ymax=sorted([start.ydata,end.ydata])
        if xmin>=xmax or ymin>=ymax:return
        self.roi=[xmin,xmax,ymin,ymax]
        self.selection.setText('ROI: X %.4f a %.4f mm; Y %.4f a %.4f mm'%(xmin,xmax,ymin,ymax));self.use.setEnabled(True)
