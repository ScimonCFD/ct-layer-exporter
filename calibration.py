"""Non-modal second panel for assigning two observed CT cuts to log layers."""
from pathlib import Path
import math
from dataclasses import replace
from PIL import Image
from PySide6.QtCore import Qt,QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QDoubleSpinBox,
    QSlider,QSpinBox,QPushButton,QTableWidget,QTableWidgetItem,QMessageBox,QFileDialog)
from engine import CACHE,scene_z_range,load_volume,sample,visible,with_references,Cancelled


class CalibrationPanel(QDialog):
    def __init__(self,controller):
        super().__init__(controller)
        self.controller=controller
        self.volume=controller.current_volume()
        self.setWindowTitle('Calibrar capas · corte CT actual')
        self.resize(1000,720)
        self.displayed_z=None;self.pixmap=None;self.reference_pixmap=None
        self.pairs=[None,None]
        if len(controller.references)==2:self.pairs=[dict(p) for p in controller.references]
        lo,hi=scene_z_range(self.volume);self.lo,self.hi=lo,hi
        layout=QVBoxLayout(self)
        note=QLabel('Recorra el CT hasta reconocer una capa, por ejemplo la última con el «7». Asigne su número. Repita con otra sección distinta y separada en altura.');note.setWordWrap(True);layout.addWidget(note)
        row=QHBoxLayout();row.addWidget(QLabel('Posición Z del CT (mm)'))
        self.z=QDoubleSpinBox();self.z.setDecimals(6);self.z.setRange(math.ceil(lo*1e6)/1e6,math.floor(hi*1e6)/1e6);self.z.setSingleStep(min(self.volume.spacing));self.z.setValue((lo+hi)/2);row.addWidget(self.z)
        previous=QPushButton('← Corte');previous.clicked.connect(lambda:self.z.setValue(self.z.value()-self.z.singleStep()));row.addWidget(previous)
        following=QPushButton('Corte →');following.clicked.connect(lambda:self.z.setValue(self.z.value()+self.z.singleStep()));row.addWidget(following);layout.addLayout(row)
        self.slider=QSlider(Qt.Horizontal);self.slider.setRange(0,2000);self.slider.setValue(1000);layout.addWidget(self.slider)
        images=QHBoxLayout()
        self.image=QLabel('Cargando corte CT…');self.image.setMinimumSize(350,280);self.image.setAlignment(Qt.AlignCenter);self.image.setStyleSheet('background:#111;color:white');images.addWidget(self.image,1)
        self.reference_image=QLabel('Opcional: abra una figura de puntos para comparar.');self.reference_image.setAlignment(Qt.AlignCenter);self.reference_image.setWordWrap(True);self.reference_image.setMinimumSize(250,280);images.addWidget(self.reference_image,1);layout.addLayout(images,1)
        open_image=QPushButton('Abrir figura de puntos para comparar…');open_image.clicked.connect(self.open_points_figure);layout.addWidget(open_image)
        self.status=QLabel('');self.status.setWordWrap(True);layout.addWidget(self.status)
        row=QHBoxLayout();row.addWidget(QLabel('Este corte corresponde a la capa número:'))
        self.layer=QSpinBox();self.layer.setRange(1,controller.total_layers.value());self.layer.setValue(controller.total_layers.value());row.addWidget(self.layer)
        self.assign=[]
        for index,label in enumerate(['Guardar referencia A','Guardar referencia B']):
            button=QPushButton(label);button.setEnabled(False);button.clicked.connect(lambda checked=False,i=index:self.assign_reference(i));row.addWidget(button);self.assign.append(button)
        layout.addLayout(row)
        self.table=QTableWidget(2,3);self.table.setHorizontalHeaderLabels(['Referencia','Número de capa','Z CT (mm)']);self.table.setMaximumHeight(105);self.table.setEditTriggers(QTableWidget.NoEditTriggers);layout.addWidget(self.table)
        self.fit=QLabel('');self.fit.setWordWrap(True);layout.addWidget(self.fit)
        row=QHBoxLayout();clear=QPushButton('Borrar referencias');clear.clicked.connect(self.clear);row.addWidget(clear)
        self.apply=QPushButton('Aplicar numeración de capas');self.apply.setEnabled(False);self.apply.clicked.connect(self.apply_references);row.addWidget(self.apply)
        close=QPushButton('Cerrar');close.clicked.connect(self.close);row.addWidget(close);layout.addLayout(row)
        self.timer=QTimer(self);self.timer.setSingleShot(True);self.timer.timeout.connect(self.render)
        self.z.valueChanged.connect(self.position_changed)
        self.slider.valueChanged.connect(self.slider_changed)
        self.refresh_references()
        self.timer.start(100)

    def slider_changed(self,value):
        self.z.setValue(self.lo+(self.hi-self.lo)*value/2000)

    def position_changed(self):
        self.slider.blockSignals(True);self.slider.setValue(round(2000*(self.z.value()-self.lo)/(self.hi-self.lo)));self.slider.blockSignals(False)
        for button in self.assign:button.setEnabled(False)
        self.status.setText('Corte solicitado: Z=%.6f mm. Esperando imagen…'%self.z.value())
        self.timer.start(200)

    def render(self):
        if not self.isVisible():return
        parent=self.controller
        if parent.worker is not None:self.timer.start(150);return
        try:
            if parent.current_volume().signature!=self.volume.signature:
                self.status.setText('El objeto ha cambiado. Cierre y vuelva a abrir este panel.');return
            s=parent.get_settings();z=self.z.value()
        except ValueError as exc:self.status.setText(str(exc));return
        # Arbitrary CT browsing does not depend on the current log numbering.
        browse=replace(s,anchor_layer=1,anchor_z=z,direction=1,step_mode='expected',origin_mode='reference',reference_pairs=[])
        path=Path(parent.temp.name)/'calibration_cut.png'
        def work(progress,cancel):
            data=load_volume(self.volume,CACHE,s.byte_order,progress,cancel)
            if cancel():raise Cancelled()
            im,_=sample(self.volume,data,browse,1)
            Image.fromarray(visible(im,s)).save(str(path))
            return z,str(path)
        def done(result):
            if not self.isVisible():return
            shown_z,filename=result
            if abs(shown_z-self.z.value())>1e-7:self.timer.start(0);return
            self.displayed_z=shown_z;self.pixmap=QPixmap(filename);self.paint_image()
            self.status.setText('Corte CT visible: Z=%.6f mm. Puede asignarle un número de capa.'%shown_z)
            for button in self.assign:button.setEnabled(True)
        parent.run_job(work,done)

    def paint_image(self):
        if self.pixmap is not None:self.image.setPixmap(self.pixmap.scaled(self.image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        if self.reference_pixmap is not None:self.reference_image.setPixmap(self.reference_pixmap.scaled(self.reference_image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def open_points_figure(self):
        filename,_=QFileDialog.getOpenFileName(self,'Figura de puntos de la capa',self.controller.logs.text(),'Imágenes (*.png *.jpg *.jpeg *.bmp)')
        if filename:
            pixmap=QPixmap(filename)
            if pixmap.isNull():QMessageBox.warning(self,'Imagen inválida','No se pudo abrir esa imagen.');return
            self.reference_pixmap=pixmap;self.paint_image()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'image'):self.paint_image()

    def assign_reference(self,index):
        if self.displayed_z is None or abs(self.displayed_z-self.z.value())>1e-7:return
        self.pairs[index]={'layer':self.layer.value(),'z_mm':self.displayed_z}
        self.refresh_references()

    def clear(self):self.pairs=[None,None];self.refresh_references()

    def refresh_references(self):
        self.apply.setEnabled(False)
        for i,pair in enumerate(self.pairs):
            for j,text in enumerate([chr(65+i),str(pair['layer']) if pair else '—','%.6f'%pair['z_mm'] if pair else '—']):
                self.table.setItem(i,j,QTableWidgetItem(text))
        if not all(self.pairs):self.fit.setText('Asigne dos referencias para calcular la relación entre número de capa y Z.');return
        try:
            s=with_references(self.controller.get_settings(),self.pairs)
            outside=min(s.z(1),s.z(s.total_layers))<self.lo or max(s.z(1),s.z(s.total_layers))>self.hi
            self.fit.setText('Paso ajustado: %.3f µm · sentido %sZ · capa 1: %.4f mm · capa %d: %.4f mm. %s'%(s.layer_step*1000,'+' if s.direction==1 else '−',s.z(1),s.total_layers,s.z(s.total_layers),'Aviso: parte del rango queda fuera del CT.' if outside else 'El rango cabe en el CT. Compruebe después una tercera capa.'))
            self.apply.setEnabled(True)
        except ValueError as exc:self.fit.setText(str(exc))

    def apply_references(self):
        try:
            if self.controller.worker is not None:raise ValueError('Espere a que termine la operación actual antes de aplicar la calibración.')
            if self.controller.current_volume().signature!=self.volume.signature:raise ValueError('El objeto ha cambiado; abra nuevamente el panel.')
            self.controller.set_references(self.pairs)
            self.accept()
        except ValueError as exc:QMessageBox.warning(self,'Referencias inválidas',str(exc))

    def closeEvent(self,event):
        self.timer.stop();super().closeEvent(event)
