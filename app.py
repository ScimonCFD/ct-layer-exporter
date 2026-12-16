"""Small desktop CT exporter. Run with Python from any directory."""
import json
import sys
import tempfile
import threading
import os
import math
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal, QUrl, QTimer
from PySide6.QtGui import QPixmap, QDesktopServices
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLineEdit, QPushButton, QFileDialog, QComboBox, QDoubleSpinBox,
    QSpinBox, QLabel, QMessageBox, QCheckBox, QGroupBox, QScrollArea, QSplitter, QTabWidget, QProgressBar, QSlider, QStackedWidget)

from engine import (ROOT, CACHE, Settings, read_project, load_volume, sample, shots,
                    comparison, export_series, visible, Cancelled, with_ct_origin, scene_z_range, height_summary, with_domain_step, with_volume_xy, with_references, specimen_settings)
from PIL import Image
import numpy as np
from viewer import VolumeViewer, surface_mesh, initial_display
from calibration import CalibrationPanel
from pulses import pulse_figure, export_pulse_figures
from roi import log_overview, RoiDialog
from i18n import LANGUAGES, load_language, save_language, set_language
from localized_widgets import QLabel, QProgressBar, QFileDialog, QMessageBox, retranslate, install_qt_language

DEFAULT_PROJECT = os.environ.get('CT_EXPORT_PROJECT','')


class WorkflowPages(QStackedWidget):
    """Let the scroll area size each step using only its visible page."""
    def sizeHint(self):
        return self.currentWidget().sizeHint() if self.currentWidget() else super().sizeHint()
    def minimumSizeHint(self):
        return self.currentWidget().minimumSizeHint() if self.currentWidget() else super().minimumSizeHint()
    def setCurrentIndex(self,index):
        super().setCurrentIndex(index);self.updateGeometry()


class Worker(QThread):
    progress = Signal(str)
    layer_progress = Signal(int,int)
    result = Signal(object)
    failed = Signal(str)
    def __init__(self, fn, with_counts=False):
        super().__init__()
        self.fn = fn
        self.with_counts=with_counts
        self.stop = threading.Event()
    def run(self):
        try:
            args=(self.progress.emit,self.stop.is_set)
            if self.with_counts:args+=(self.layer_progress.emit,)
            self.result.emit(self.fn(*args))
        except Cancelled:
            self.failed.emit('Operación cancelada. Si había exportación, se conserva su estado parcial.')
        except Exception as exc:
            self.failed.emit(str(exc))


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.language=load_language();set_language(self.language)
        install_qt_language(self.language)
        self.setWindowTitle('CT por capa · Visor 3D y exportación')
        self.resize(1400, 850)
        self.worker = None
        self.volumes = []
        self.loaded_path = ''
        self.last_preview = None
        self.export_running=False
        self.restoring_config = False
        self.desired_volume = ''
        self.current_preset = None
        self.display_pending = True
        self.preserve_loaded_contrast = False
        self.confirmed_roi_context = None
        self.pending_roi_context = None
        self.hidden_settings = {}
        self.references=[]
        self.reference_volume=None
        self.calibration_panel=None
        self.manual_z=None
        self.live_result=None
        self.live_request=0
        self.live_timer=QTimer(self);self.live_timer.setSingleShot(True);self.live_timer.timeout.connect(self.refresh_live_ct)
        self.pulse_result=None;self.pulse_request=0;self.pulse_cache={}
        self.pulse_timer=QTimer(self);self.pulse_timer.setSingleShot(True);self.pulse_timer.timeout.connect(self.refresh_pulses)
        self.temp = tempfile.TemporaryDirectory(prefix='ct_gui_')
        self.fields = {}
        self.workflow_step=0
        main = QVBoxLayout(self)
        language_row=QHBoxLayout();language_row.addStretch();language_row.addWidget(QLabel('Idioma / Language / Lingua'))
        self.language_selector=QComboBox();self.language_selector.setProperty('language_selector',True)
        for code,name in LANGUAGES.items():self.language_selector.addItem(name,code)
        self.language_selector.setCurrentIndex(list(LANGUAGES).index(self.language));language_row.addWidget(self.language_selector);main.addLayout(language_row)
        self.step_buttons=[];step_row=QHBoxLayout()
        for index,title in enumerate(['1 · Cargar CT','2 · Logs y muestra','3 · Referencias','4 · Comprobar','5 · Exportar']):
            button=QPushButton(title);button.setCheckable(True);button.setStyleSheet('QPushButton{padding:8px;} QPushButton:checked{background:#d5e9fb;color:#123b60;font-weight:bold;border:2px solid #367bb5;}')
            button.clicked.connect(lambda checked=False,i=index:self.go_to_step(i));step_row.addWidget(button);self.step_buttons.append(button)
        main.addLayout(step_row)
        self.step_instruction=QLabel();self.step_instruction.setWordWrap(True);self.step_instruction.setStyleSheet('padding:8px;background:#eaf2fa;color:#163652;');main.addWidget(self.step_instruction)
        self.banner = QLabel('Origen automático: capa 1 en el inicio del volumen CT. Compruebe sentido y cobertura; el volumen puede contener aire o recortes.')
        self.banner.setWordWrap(True)
        self.banner.setStyleSheet('background:#fff1cc;color:#4d3900;padding:10px;')
        main.addWidget(self.banner)
        split = QSplitter(Qt.Horizontal)
        main.addWidget(split, 1)
        left = QWidget(); layout = QVBoxLayout(left)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setWidget(left)
        split.addWidget(scroll)
        self.workflow_pages=WorkflowPages();self.step_layouts=[]
        for _ in range(5):
            page=QWidget();page_layout=QVBoxLayout(page);page_layout.setContentsMargins(0,0,0,0);self.step_layouts.append(page_layout);self.workflow_pages.addWidget(page)
        layout.addWidget(self.workflow_pages)
        source = QGroupBox('1 · Cargar objeto CT'); form = QFormLayout(source)
        self.project = QLineEdit(DEFAULT_PROJECT)
        b = QPushButton('Cargar .vgl…'); b.clicked.connect(self.browse_project)
        row = QHBoxLayout(); row.addWidget(self.project); row.addWidget(b); form.addRow('Proyecto', row)
        self.load_btn = QPushButton('Leer objetos del proyecto'); self.load_btn.clicked.connect(self.inspect)
        form.addRow(self.load_btn)
        self.objects = QComboBox(); self.objects.currentIndexChanged.connect(self.object_changed)
        self.objects.setProperty('i18n_data_items',True)
        form.addRow('Objeto', self.objects)
        self.info = QLabel('Seleccione un proyecto VGL con sus datos [vg-data].'); self.info.setWordWrap(True); form.addRow(self.info)
        self.step_layouts[0].addWidget(source)
        layers = QGroupBox('3 · Calibrar las capas'); form = QFormLayout(layers)
        range_note=QLabel('Indique el número total de capas. Después identifique dos cortes CT y asigne a cada uno su número de capa del log. Las demás posiciones se calculan con espaciado regular.');range_note.setWordWrap(True);form.addRow(range_note)
        self.extent_field=QLineEdit();self.extent_field.setReadOnly(True);form.addRow('Extensión Z del CT (mm)',self.extent_field)
        self.total_layers=QSpinBox();self.total_layers.setRange(2,100000);self.total_layers.setValue(766)
        self.calculated_field=QLineEdit();self.calculated_field.setReadOnly(True);form.addRow('Altura por capa calculada',self.calculated_field)
        self.coverage=QLabel('Cargue un volumen para calcular la cobertura.');self.coverage.setWordWrap(True);form.addRow(self.coverage)
        self.number(form,'layer_step','Altura esperada de capa (mm)',.03,6,minimum=.000001)
        self.step_mode=QComboBox();self.step_mode.addItem('Usar calculada: extensión / (N − 1)','domain');self.step_mode.addItem('Usar altura esperada del usuario','expected');form.addRow('Paso para exportar',self.step_mode)
        self.step_mode.addItem('Usar dos cortes identificados','calibrated');self.step_mode.model().item(2).setEnabled(False)
        self.effective_field=QLineEdit();self.effective_field.setReadOnly(True);form.addRow('Paso efectivo de exportación',self.effective_field)
        self.calibrate_btn=QPushButton('Calibrar con cortes CT…');self.calibrate_btn.clicked.connect(self.open_calibration);form.addRow(self.calibrate_btn)
        self.reference_info=QLabel('Sin cortes identificados.');self.reference_info.setWordWrap(True);form.addRow(self.reference_info)
        clear_refs=QPushButton('Quitar calibración de capas');clear_refs.clicked.connect(self.clear_references);form.addRow(clear_refs)
        self.height_warning=QLabel('La extensión se refiere al volumen CT, no a una segmentación del material.');self.height_warning.setWordWrap(True);form.addRow(self.height_warning)
        self.direction = QComboBox(); self.direction.addItem('+Z al aumentar capa (por confirmar)',1); self.direction.addItem('−Z al aumentar capa (por confirmar)',-1)
        form.addRow('Sentido de fabricación',self.direction)
        self.number(form,'pixel','Paso del píxel (mm)',.015913,6,minimum=.001)
        self.byte_order=QComboBox(); self.byte_order.addItem('Little endian (usado en la prueba)','little');self.byte_order.addItem('Big endian','big');form.addRow('Bytes del volumen',self.byte_order)
        self.step_layouts[2].addWidget(layers)
        align = QGroupBox('Datos del objeto · Extensión X/Y automática'); form=QFormLayout(align)
        self.xy_fields={}
        for key,label in [('xmin','X mínima (mm)'),('xmax','X máxima (mm)'),('ymin','Y mínima (mm)'),('ymax','Y máxima (mm)')]:
            w=QLineEdit();w.setReadOnly(True);self.xy_fields[key]=w;form.addRow(label,w)
        self.xy_note=QLabel('Se calcularán los límites del volumen al cargar el objeto.');self.xy_note.setWordWrap(True);form.addRow(self.xy_note)
        self.step_layouts[0].addWidget(align)
        contrast=QGroupBox('Contraste del CT');form=QFormLayout(contrast)
        self.number(form,'black','Negro (intensidad)',2700,0,minimum=0)
        self.number(form,'white','Blanco (intensidad)',8000,0,minimum=1)
        self.step_layouts[2].addWidget(contrast)
        logs_group=QGroupBox('2 · Logs y zona de la muestra');form=QFormLayout(logs_group)
        form.addRow('Número total de capas',self.total_layers)
        self.logs=QLineEdit(str(ROOT/'raw data')); b=QPushButton('Elegir…');b.clicked.connect(self.browse_logs)
        row=QHBoxLayout();row.addWidget(self.logs);row.addWidget(b);form.addRow('Carpeta logs',row)
        self.pulse_roi_fields=[]
        roi_note=QLabel('ROI significa región de interés (Region of Interest): aquí es el rectángulo que delimita su muestra entre todos los puntos del log. Solo se usarán los puntos dentro del rectángulo. Se define con X mínima, X máxima, Y mínima e Y máxima, en coordenadas de la máquina; no son las coordenadas del CT. Cambiar de objeto o de carpeta de logs requiere confirmar la ROI de nuevo.');roi_note.setWordWrap(True);form.addRow(roi_note)
        self.choose_roi_btn=QPushButton('Elegir ROI en la vista completa del log…');self.choose_roi_btn.clicked.connect(self.choose_roi);form.addRow(self.choose_roi_btn)
        for label,value in zip(['Logs X mín (mm)','Logs X máx (mm)','Logs Y mín (mm)','Logs Y máx (mm)'],[0,0,0,0]):
            field=QDoubleSpinBox();field.setDecimals(4);field.setRange(-100000,100000);field.setValue(value);field.setKeyboardTracking(False)
            self.pulse_roi_fields.append(field);form.addRow(label,field)
        self.confirm_roi_btn=QPushButton('Confirmar ROI para este objeto');self.confirm_roi_btn.clicked.connect(self.confirm_roi);form.addRow(self.confirm_roi_btn)
        self.roi_status=QLabel('ROI pendiente: seleccione la muestra antes de mostrar pulsos.');self.roi_status.setWordWrap(True);form.addRow(self.roi_status)
        self.pulse_export_btn=QPushButton('Generar figuras de todas las capas');self.pulse_export_btn.clicked.connect(self.export_pulses);form.addRow(self.pulse_export_btn)
        figbtn=QPushButton('Abrir figura existente de la capa');figbtn.clicked.connect(self.open_reference);form.addRow(figbtn)
        self.step_layouts[1].addWidget(logs_group)
        verification=QGroupBox('4 · Comprobar otra capa');vf=QVBoxLayout(verification)
        note=QLabel('Elija arriba una capa distinta de las dos referencias. Compare el corte CT calculado con los pulsos del log. Si las formas no corresponden, vuelva al paso 3 y ajuste las referencias.');note.setWordWrap(True);vf.addWidget(note)
        note=QLabel('La comprobación es visual: el programa no confirma automáticamente que ambas formas correspondan a la misma capa.');note.setWordWrap(True);vf.addWidget(note)
        self.step_layouts[3].addWidget(verification)
        self.export_summary=QLabel();self.export_summary.setWordWrap(True)
        navigation=QHBoxLayout();self.previous_step=QPushButton('Anterior');self.previous_step.clicked.connect(lambda:self.go_to_step(self.workflow_step-1));navigation.addWidget(self.previous_step)
        self.next_step=QPushButton('Siguiente');self.next_step.clicked.connect(lambda:self.go_to_step(self.workflow_step+1));navigation.addWidget(self.next_step);layout.addLayout(navigation)
        self.save_cfg=QPushButton('Guardar configuración…');self.save_cfg.clicked.connect(self.save_settings)
        self.load_cfg=QPushButton('Cargar configuración…');self.load_cfg.clicked.connect(self.load_settings)
        row=QHBoxLayout();row.addWidget(self.save_cfg);row.addWidget(self.load_cfg);layout.addLayout(row)
        layout.addStretch()
        right=QWidget();rl=QVBoxLayout(right);split.addWidget(right);split.setSizes([510,890])
        self.compare_controls=QWidget();row=QHBoxLayout(self.compare_controls);row.setContentsMargins(0,0,0,0);self.preview_layer=QSpinBox();self.preview_layer.setRange(1,self.total_layers.value());self.preview_layer.setValue(1);row.addWidget(QLabel('Capa a comprobar'));row.addWidget(self.preview_layer)
        self.preview_btn=QPushButton('Vista previa');self.preview_btn.clicked.connect(self.preview);row.addWidget(self.preview_btn);rl.addWidget(self.compare_controls)
        self.tabs=QTabWidget();rl.addWidget(self.tabs,1)
        viewer_page=QWidget();vp=QVBoxLayout(viewer_page)
        controls=QHBoxLayout();self.mesh_threshold=QDoubleSpinBox();self.mesh_threshold.setRange(0,65535);self.mesh_threshold.setValue(3900);controls.addWidget(QLabel('Umbral superficie 3D'));controls.addWidget(self.mesh_threshold)
        self.mesh_btn=QPushButton('Actualizar visor 3D');self.mesh_btn.clicked.connect(self.build_3d);controls.addWidget(self.mesh_btn);vp.addLayout(controls)
        self.slice_z=QDoubleSpinBox();self.slice_z.setDecimals(6);self.slice_z.setRange(-100000,100000);self.slice_z.setSingleStep(.015913)
        self.slice_z.setKeyboardTracking(False);self.slice_z.setMinimumWidth(150)
        self.slice_z.setToolTip('Escriba la Z en milímetros y pulse Enter o «Ir a Z» para mover el plano y ver el corte CT.')
        zrow=QHBoxLayout();zrow.addWidget(QLabel('Escribir Z del plano (mm):'));zrow.addWidget(self.slice_z)
        self.go_z=QPushButton('Ir a Z');self.go_z.clicked.connect(self.go_to_z);zrow.addWidget(self.go_z)
        self.z_min_btn=QPushButton('Z mín');self.z_min_btn.clicked.connect(lambda:self.go_to_z_boundary(False));zrow.addWidget(self.z_min_btn)
        self.z_max_btn=QPushButton('Z máx');self.z_max_btn.clicked.connect(lambda:self.go_to_z_boundary(True));zrow.addWidget(self.z_max_btn)
        zrow.addStretch();vp.addLayout(zrow)
        self.z_slider=QSlider(Qt.Horizontal);self.z_slider.setRange(0,2000);vp.addWidget(self.z_slider)
        self.two_panels=QSplitter(Qt.Horizontal)
        self.viewer=VolumeViewer();self.two_panels.addWidget(self.viewer)
        ct_panel=QWidget();ct_layout=QVBoxLayout(ct_panel)
        self.live_title=QLabel('Corte CT en el plano marcado');self.live_title.setWordWrap(True);ct_layout.addWidget(self.live_title)
        self.live_image=QLabel('El corte CT aparecerá aquí al cargar el objeto.');self.live_image.setAlignment(Qt.AlignCenter);self.live_image.setMinimumSize(220,240);self.live_image.setStyleSheet('background:#111;color:white;');ct_layout.addWidget(self.live_image,1)
        self.pending_references=[None,None]
        refrow=QHBoxLayout();refrow.addWidget(QLabel('Este corte corresponde a la capa:'))
        self.assign_layer=QSpinBox();self.assign_layer.setRange(1,self.total_layers.value());refrow.addWidget(self.assign_layer);ct_layout.addLayout(refrow)
        refrow=QHBoxLayout()
        for index in range(2):
            button=QPushButton('Guardar referencia '+str(index+1));button.clicked.connect(lambda checked=False,i=index:self.assign_live_reference(i));refrow.addWidget(button)
        ct_layout.addLayout(refrow)
        self.pending_info=QLabel('Identifique dos cortes para calibrar la numeración.');self.pending_info.setWordWrap(True);ct_layout.addWidget(self.pending_info)
        self.apply_live=QPushButton('Aplicar numeración de capas');self.apply_live.clicked.connect(self.apply_live_references);ct_layout.addWidget(self.apply_live)
        self.two_panels.addWidget(ct_panel)
        pulse_panel=QWidget();pl=QVBoxLayout(pulse_panel)
        pr=QHBoxLayout();pr.addWidget(QLabel('Capa del log:'));self.pulse_layer=QSpinBox();self.pulse_layer.setRange(1,self.total_layers.value());pr.addWidget(self.pulse_layer);pl.addLayout(pr)
        self.pulse_title=QLabel('Pulsos reconstruidos desde los logs en la zona de la muestra.');self.pulse_title.setWordWrap(True);pl.addWidget(self.pulse_title)
        self.pulse_image=QLabel('Seleccione una capa y pulse «Mostrar pulsos».');self.pulse_image.setAlignment(Qt.AlignCenter);self.pulse_image.setMinimumSize(220,240);self.pulse_image.setStyleSheet('background:white;color:#222;');pl.addWidget(self.pulse_image,1)
        self.pulse_image.setWordWrap(True)
        self.show_pulses_btn=QPushButton('Mostrar pulsos');self.show_pulses_btn.clicked.connect(self.request_pulses);pl.addWidget(self.show_pulses_btn)
        hint=QLabel('Cambiar esta capa conserva la Z del CT. Compare las formas antes de guardar una referencia. Las coordenadas CT y máquina pueden tener orientaciones distintas.');hint.setWordWrap(True);pl.addWidget(hint)
        self.two_panels.addWidget(pulse_panel);self.two_panels.setSizes([400,400,400]);vp.addWidget(self.two_panels,1)
        vp.addWidget(QLabel('Arrastre desde cualquier parte para girar · rueda: zoom · plano amarillo: corte seleccionado.'))
        self.tabs.addTab(viewer_page,'Objeto 3D · corte CT · pulsos')
        slices=QWidget();sl=QVBoxLayout(slices)
        self.preview_kind=QComboBox();self.preview_kind.addItems(['CT y pulsos: comparación visual','Solo CT']);self.preview_kind.currentIndexChanged.connect(self.render_preview);sl.addWidget(self.preview_kind)
        self.image=QLabel('Cargue un objeto y pulse «Vista previa».');self.image.setAlignment(Qt.AlignCenter);self.image.setMinimumSize(400,300);self.image.setStyleSheet('background:#20242a;color:#dbe2ec;');sl.addWidget(self.image,1)
        self.tabs.addTab(slices,'Corte y comparación')
        self.caption=QLabel('Los puntos son coordenadas demandadas registradas por la máquina; no son una medición del material fundido.');self.caption.setWordWrap(True);rl.addWidget(self.caption)
        export_group=QGroupBox('5 · Exportar resultados');export_layout=QVBoxLayout(export_group);export_layout.addWidget(self.export_summary)
        row=QHBoxLayout();self.output=QLineEdit(str(ROOT/'ct_export'/'exportacion_gui'));b=QPushButton('Elegir salida…');b.clicked.connect(self.browse_output);row.addWidget(self.output);row.addWidget(b);export_layout.addLayout(row)
        self.comparisons=QCheckBox('Guardar comparación CT y pulsos para cada capa');self.comparisons.setChecked(True);export_layout.addWidget(self.comparisons)
        self.export_btn=QPushButton('Exportar capas');self.export_btn.clicked.connect(self.export);export_layout.addWidget(self.export_btn)
        self.open_btn=QPushButton('Abrir última exportación');self.open_btn.setEnabled(False);self.open_btn.clicked.connect(self.open_output);export_layout.addWidget(self.open_btn)
        self.step_layouts[4].addWidget(export_group)
        for page_layout in self.step_layouts:page_layout.addStretch()
        self.export_progress=QProgressBar();self.export_progress.setRange(0,100);self.export_progress.setValue(0);self.export_progress.setFormat('Sin exportación en curso');main.addWidget(self.export_progress)
        self.status=QLabel('Preparado.');self.status.setWordWrap(True)
        self.cancel_btn=QPushButton('Cancelar');self.cancel_btn.setEnabled(False);self.cancel_btn.clicked.connect(self.cancel)
        status_row=QHBoxLayout();status_row.addWidget(self.status,1);status_row.addWidget(self.cancel_btn);main.addLayout(status_row)
        self.last_output=None
        self.preview_layer.valueChanged.connect(self.layer_changed)
        self.slice_z.valueChanged.connect(self.z_changed)
        self.z_slider.valueChanged.connect(self.slider_z_changed)
        self.pulse_layer.valueChanged.connect(self.assign_layer.setValue)
        self.assign_layer.valueChanged.connect(self.pulse_layer.setValue)
        self.pulse_layer.valueChanged.connect(self.request_pulses)
        self.logs.textChanged.connect(self.request_pulses)
        for field in self.pulse_roi_fields:field.valueChanged.connect(self.request_pulses)
        for key in ['black','white']:self.fields[key].valueChanged.connect(self.update_cut_plane)
        for field in self.pulse_roi_fields:field.valueChanged.connect(self.invalidate_roi)
        self.logs.textChanged.connect(self.invalidate_roi)
        self.project.textChanged.connect(self.invalidate_roi)
        for key in ['layer_step']:
            self.fields[key].valueChanged.connect(self.update_cut_plane)
        self.direction.currentIndexChanged.connect(self.update_cut_plane)
        self.direction.currentIndexChanged.connect(self.update_coverage)
        self.total_layers.valueChanged.connect(self.heights_changed)
        self.step_mode.currentIndexChanged.connect(self.heights_changed)
        self.fields['layer_step'].valueChanged.connect(self.heights_changed)
        preset_path=os.environ.get('CT_EXPORT_PRESET','')
        if preset_path:
            QTimer.singleShot(0,lambda:self.apply_configuration(preset_path))
        self.go_to_step(0)
        retranslate(self)
        self.language_selector.currentIndexChanged.connect(self.change_language)

    def go_to_step(self,index):
        if not 0<=index<5:return
        self.workflow_step=index;self.workflow_pages.setCurrentIndex(index)
        for i,button in enumerate(self.step_buttons):
            button.setChecked(i==index)
        self.previous_step.setEnabled(index>0);self.next_step.setEnabled(index<4)
        instructions=[
            'Paso 1 de 5 · Cargue el proyecto VGL y seleccione el volumen de la muestra. Después pulse Siguiente.',
            'Paso 2 de 5 · Seleccione los logs y revise la zona de la muestra en coordenadas de máquina. Puede generar todas las figuras de pulsos aquí.',
            'Paso 3 de 5 · Elija una capa del log, recorra la Z del CT hasta reconocerla y guarde la referencia 1. Repita con otra capa, guarde la referencia 2 y pulse Aplicar numeración de capas.',
            'Paso 4 de 5 · Elija una tercera capa en «Capa a comprobar». Compare el corte CT calculado con los pulsos del log para revisar el ajuste.',
            'Paso 5 de 5 · Revise la numeración y la carpeta de salida. Pulse Exportar capas y siga el progreso en la barra inferior.'
        ]
        self.step_instruction.setText(instructions[index])
        self.compare_controls.setVisible(index==3)
        if index in (2,3):self.tabs.setCurrentIndex(0)
        if index==4:
            mode='Dos referencias identificadas' if self.step_mode.currentData()=='calibrated' else 'Distribución geométrica sin referencias'
            summary='Se procesarán las capas 1 a %d.\nNumeración: %s.'%(self.total_layers.value(),mode)
            if self.step_mode.currentData()=='calibrated':
                summary+='\nReferencias: '+'; '.join('capa %d → Z %.6f mm'%(p['layer'],p['z_mm']) for p in self.references)
            summary+='\nLas capas fuera del CT se registran en el CSV sin imagen.'
            self.export_summary.setText(summary)

    def change_language(self):
        self.language=self.language_selector.currentData();set_language(self.language)
        install_qt_language(self.language)
        retranslate(self);self.viewer.retranslate()
        if self.pulse_request:self.request_pulses()
        try:save_language(self.language)
        except OSError as exc:self.status.setText(str(exc))

    def number(self,form,key,label,value,decimals,minimum=-100000):
        w=QDoubleSpinBox();w.setDecimals(decimals);w.setRange(minimum,100000);w.setValue(value);w.setSingleStep(.01 if decimals else 100);self.fields[key]=w;form.addRow(label,w)

    def get_settings(self):
        s=Settings(**{k:w.value() for k,w in self.fields.items()})
        s.language=self.language
        s.pulse_roi=[field.value() for field in self.pulse_roi_fields]
        s.direction=self.direction.currentData();s.byte_order=self.byte_order.currentData();s.logs=self.logs.text()
        for key,value in self.hidden_settings.items():setattr(s,key,value)
        s.first=1;s.last=self.total_layers.value();s.origin_mode='ct_boundary'
        s.total_layers=self.total_layers.value();s.expected_layer_step=s.layer_step;s.step_mode=self.step_mode.currentData()
        if s.step_mode=='calibrated':
            s=with_references(s,self.references)
        else:
            if s.step_mode=='domain':s=with_domain_step(self.current_volume(),s)
            s=with_ct_origin(self.current_volume(),s)
        s=with_volume_xy(self.current_volume(),s)
        s.validate();return s

    def heights_changed(self):
        self.preview_layer.setMaximum(self.total_layers.value())
        self.assign_layer.setMaximum(self.total_layers.value())
        self.pulse_layer.setMaximum(self.total_layers.value())
        self.direction.setEnabled(self.step_mode.currentData()!='calibrated')
        self.update_coverage();self.update_cut_plane()

    def open_calibration(self):
        try:self.current_volume()
        except ValueError as exc:self.error(str(exc));return
        self.go_to_step(2)
        self.slice_z.setFocus()

    def assign_live_reference(self,index):
        if self.live_result is None:
            self.pending_info.setText('Espere a que aparezca el corte CT antes de asignarlo.');return
        self.pending_references[index]={'layer':self.assign_layer.value(),'z_mm':self.live_result['z']}
        self.pending_info.setText('; '.join('Referencia %d: capa %d → Z %.6f mm'%(i+1,p['layer'],p['z_mm']) for i,p in enumerate(self.pending_references) if p))

    def apply_live_references(self):
        try:
            if any(p is None for p in self.pending_references):raise ValueError('Guarde primero las dos referencias.')
            self.set_references(self.pending_references)
            self.preview_layer.setValue(self.assign_layer.value())
            self.layer_changed()
        except (ValueError,TypeError) as exc:self.error(str(exc))

    def set_references(self,pairs):
        fitted=with_references(Settings(total_layers=self.total_layers.value()),pairs)
        lo,hi=scene_z_range(self.current_volume())
        if any(p['z_mm']<lo-1e-6 or p['z_mm']>hi+1e-6 for p in fitted.reference_pairs):
            raise ValueError('Las referencias deben quedar dentro de este CT.')
        self.references=fitted.reference_pairs;self.reference_volume=self.current_volume().signature
        self.step_mode.model().item(2).setEnabled(True);self.step_mode.setCurrentIndex(2)
        self.direction.setCurrentIndex(0 if fitted.direction==1 else 1)
        self.reference_info.setText('Referencias: '+ '; '.join('capa %d → Z %.6f mm'%(p['layer'],p['z_mm']) for p in self.references))
        self.banner.setText('Numeración calibrada con dos cortes identificados por el usuario. Compruebe una tercera capa para validar el ajuste.')
        self.heights_changed()

    def clear_references(self):
        self.references=[];self.reference_volume=None
        self.pending_references=[None,None]
        self.pending_info.setText('Identifique dos cortes para calibrar la numeración.')
        if self.step_mode.currentData()=='calibrated':self.step_mode.setCurrentIndex(0)
        self.step_mode.model().item(2).setEnabled(False)
        self.reference_info.setText('Sin cortes identificados.')
        self.banner.setText('Origen automático: capa 1 en el inicio del CT. La distribución geométrica no está registrada con los logs.')
        self.heights_changed()

    def update_coverage(self):
        try:
            v=self.current_volume();s=self.get_settings();lo,hi=scene_z_range(v)
            self.update_xy_display(s)
            summary=height_summary(v,s)
            self.extent_field.setText('%.6f'%summary['ct_extent_z_mm'])
            self.calculated_field.setText('%.8f mm  (%.3f µm)'%(summary['calculated_step_mm'],1000*summary['calculated_step_mm']))
            self.effective_field.setText('%.8f mm  (%.3f µm)'%(s.layer_step,1000*s.layer_step))
            if summary['mismatch']:
                self.height_warning.setText('Aviso: calculada %.3f µm ≠ esperada %.3f µm. Diferencia: %+.3f µm (%+.2f%%). El cálculo usa el volumen CT y %d intervalos, no mide el espesor real de fabricación.'%(1000*summary['calculated_step_mm'],1000*summary['expected_step_mm'],1000*summary['difference_mm'],summary['difference_percent'],summary['intervals']))
                self.height_warning.setStyleSheet('background:#fff1cc;color:#4d3900;padding:6px;')
            else:
                self.height_warning.setText('La altura calculada coincide con la esperada dentro de la tolerancia numérica (0,001 µm). Extensión del volumen CT; no del material segmentado.')
                self.height_warning.setStyleSheet('background:#def2e4;color:#17452a;padding:6px;')
            if s.step_mode=='calibrated':
                difference=100*(s.layer_step-s.expected_layer_step)/s.expected_layer_step
                self.height_warning.setText('Calibración por referencias: %.3f µm/capa; esperada %.3f µm (%+.2f%%). La altura total/N es solo informativa y no determina esta numeración.'%(1000*s.layer_step,1000*s.expected_layer_step,difference))
                self.height_warning.setStyleSheet('background:#fff1cc;color:#4d3900;padding:6px;')
            available=int(np.floor((hi-lo)/s.layer_step+1e-8))+1
            outside=min(s.z(s.first),s.z(s.last))<lo-1e-7 or max(s.z(s.first),s.z(s.last))>hi+1e-7
            self.coverage.setText('Altura CT: %.3f mm · unas %d capas a %.3f mm. %s'% (hi-lo,available,s.layer_step,'El rango solicitado excede el CT; los cortes fuera se registrarán sin imagen.' if outside else 'El rango solicitado cabe en la altura del CT.'))
        except (ValueError,AttributeError):
            self.extent_field.clear();self.calculated_field.clear();self.effective_field.clear()
            for w in self.xy_fields.values():w.clear()

    def update_xy_display(self,s):
        for key,w in self.xy_fields.items():w.setText('%.6f'%getattr(s,key))
        calibrated=any(abs(x)>1e-12 for x in [s.tx,s.ty,s.angle])
        self.xy_note.setText('Límites del volumen CT completo, no de material segmentado. '+('Se aplica la alineación CT → máquina de la configuración cargada.' if calibrated else 'Coordenadas de escena CT. No hay alineación con los logs cargada; la superposición no está registrada.'))

    def browse_project(self):
        path,_=QFileDialog.getOpenFileName(self,'Proyecto CT',str(ROOT),'VGSTUDIO (*.vgl)')
        if path:
            self.project.setText(path);self.inspect()

    def browse_logs(self):
        path=QFileDialog.getExistingDirectory(self,'Carpeta logs',self.logs.text())
        if path:self.logs.setText(path)

    def browse_output(self):
        path=QFileDialog.getExistingDirectory(self,'Carpeta donde crear la exportación',str(ROOT/'ct_export'))
        if path:self.output.setText(str(Path(path)/'exportacion_gui'))

    def run_job(self,fn,done,with_counts=False):
        if self.worker is not None:return
        for w in [self.load_btn,self.export_btn,self.preview_btn,self.save_cfg,self.load_cfg,self.mesh_btn,self.pulse_export_btn,self.choose_roi_btn]:w.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.worker=Worker(fn,with_counts)
        self.worker.progress.connect(self.status.setText)
        self.worker.layer_progress.connect(self.update_export_progress)
        self.worker.result.connect(done)
        self.worker.failed.connect(self.error)
        self.worker.finished.connect(self.finished)
        self.worker.start()

    def finished(self):
        for w in [self.load_btn,self.export_btn,self.preview_btn,self.save_cfg,self.load_cfg,self.mesh_btn,self.pulse_export_btn,self.choose_roi_btn]:w.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        if self.export_running:
            if self.export_progress.maximum()==0:
                self.export_progress.setRange(0,100);self.export_progress.setValue(0);self.export_progress.setFormat('Preparación interrumpida')
            elif self.export_progress.value()<self.export_progress.maximum():
                self.export_progress.setFormat('%p% · %v/%m capas procesadas · interrumpida')
            self.export_running=False
        self.worker.deleteLater();self.worker=None

    def update_export_progress(self,processed,total):
        self.export_progress.setRange(0,total)
        self.export_progress.setValue(processed)
        self.export_progress.setFormat('%p% · %v/%m capas procesadas')

    def error(self,text):
        self.status.setText(text);QMessageBox.warning(self,'No se pudo completar',text)

    def inspect(self):
        path=self.project.text()
        def done(result):
            self.volumes,errors=result;self.loaded_path=str(Path(path).resolve())
            if not self.restoring_config:self.clear_references()
            self.objects.clear()
            for v in self.volumes:self.objects.addItem(v.name)
            if self.desired_volume:
                index=self.objects.findText(self.desired_volume)
                if index>=0:self.objects.setCurrentIndex(index)
                self.desired_volume=''
            if not self.restoring_config:
                for key in ['tx','ty','angle']:self.hidden_settings[key]=0
            if self.references:self.reference_volume=self.volumes[self.objects.currentIndex()].signature
            self.object_changed()
            if self.pending_roi_context:
                if self.pending_roi_context==self.roi_context():
                    self.confirmed_roi_context=self.pending_roi_context
                    self.roi_status.setText('ROI confirmada para este objeto y estos logs. Selección visual, no validación automática.')
                self.pending_roi_context=None
            self.restoring_config=False
            self.update_coverage()
            self.status.setText('Proyecto leído. '+('Objetos omitidos: '+'; '.join(errors) if errors else ''))
            QTimer.singleShot(150,self.build_3d)
        self.run_job(lambda progress,cancel:read_project(path),done)

    def object_changed(self):
        k=self.objects.currentIndex()
        if 0<=k<len(self.volumes):
            self.invalidate_roi()
            self.display_pending=True
            self.preserve_loaded_contrast=self.restoring_config
            v=self.volumes[k];self.info.setText('%s · %s vóxeles · paso %s mm. Volumen completo, sin máscaras de análisis.'%(v.name,' × '.join(map(str,v.grid)),', '.join('%.6f'%x for x in v.spacing)))
            if self.reference_volume is not None and v.signature!=self.reference_volume:self.clear_references()
            if hasattr(self,'viewer'):
                self.viewer.ready=False
            # Start inside the CT, rather than at an oblique bounding-box corner.
            # This browsing position does not change the layer-to-Z mapping.
            lo,hi=scene_z_range(v)
            self.manual_z=(lo+hi)/2;self.live_request+=1;self.live_result=None
            self.pending_references=[None,None]
            self.pending_info.setText('Identifique dos cortes para calibrar la numeración.')
            if hasattr(self,'live_image'):self.live_image.clear();self.live_image.setText('Cargando objeto…')
            if hasattr(self,'xy_fields'):self.update_coverage()

    def current_volume(self):
        if str(Path(self.project.text()).resolve())!=self.loaded_path or not self.volumes:
            raise ValueError('Primero pulse «Leer objetos del proyecto».')
        return self.volumes[self.objects.currentIndex()]

    def current_cut(self):
        s=self.get_settings();layer=self.preview_layer.value()
        if self.manual_z is not None:
            return replace(s,anchor_layer=1,anchor_z=self.manual_z,direction=1),1
        return s,layer

    def layer_changed(self):
        if self.workflow_step==3:self.pulse_layer.setValue(self.preview_layer.value())
        self.manual_z=None;self.update_cut_plane()

    def z_changed(self):
        self.manual_z=self.slice_z.value();self.update_cut_plane()

    def go_to_z(self):
        self.slice_z.interpretText()
        self.z_changed()
        self.tabs.setCurrentIndex(0)

    def go_to_z_boundary(self,maximum):
        try:
            lo,hi=scene_z_range(self.current_volume())
        except ValueError as exc:
            self.error(str(exc));return
        self.manual_z=hi if maximum else lo
        self.update_cut_plane()
        self.tabs.setCurrentIndex(0)

    def slider_z_changed(self,value):
        try:
            lo,hi=scene_z_range(self.current_volume())
            self.slice_z.setValue(lo+(hi-lo)*value/2000)
        except ValueError:pass

    def update_cut_plane(self):
        try:
            s,layer=self.current_cut();z=s.z(layer)
            lo,hi=scene_z_range(self.current_volume())
            self.slice_z.blockSignals(True)
            # Keep an out-of-volume mapped layer visible numerically rather than
            # silently clamping its plane to another Z.
            self.slice_z.setRange(min(math.ceil(lo*1e6)/1e6,z),max(math.floor(hi*1e6)/1e6,z))
            self.slice_z.setSingleStep(min(self.current_volume().spacing));self.slice_z.setValue(z);self.slice_z.blockSignals(False)
            self.z_slider.blockSignals(True);self.z_slider.setValue(round(2000*(z-lo)/(hi-lo)));self.z_slider.blockSignals(False)
            self.viewer.set_cut(s,layer)
            self.live_request+=1;self.live_result=None
            self.live_title.setText('Corte CT solicitado: Z=%.6f mm'%z)
            self.live_image.clear();self.live_image.setText('Actualizando corte CT…')
            if self.viewer.ready:self.live_timer.start(180)
        except (ValueError,AttributeError):pass

    def refresh_live_ct(self):
        if not self.viewer.ready:return
        if self.worker is not None:self.live_timer.start(150);return
        try:v=self.current_volume();s,layer=self.current_cut()
        except ValueError:return
        request=self.live_request;path=Path(self.temp.name)/'live_ct.png';z=s.z(layer)
        def work(progress,cancel):
            data=load_volume(v,CACHE,s.byte_order,progress,cancel)
            if cancel():raise Cancelled()
            try:im,meta=sample(v,data,s,layer)
            except ValueError as exc:
                if 'completamente fuera' in str(exc):return {'outside':True,'z':z}
                raise
            Image.fromarray(visible(im,s)).save(str(path))
            return {'outside':False,'z':meta['ct_scene_z_mm'],'path':str(path),'signature':v.signature}
        def done(result):
            if request!=self.live_request:self.live_timer.start(0);return
            if result['outside']:
                self.live_title.setText('Z=%.6f mm · fuera del volumen CT'%result['z']);self.live_image.setText('No hay datos CT en ese plano.');return
            self.live_result=result;self.render_live_ct()
            self.live_title.setText('Corte CT visible: Z=%.6f mm · mismo plano amarillo del panel 3D'%result['z'])
        self.run_job(work,done)

    def render_live_ct(self):
        if self.live_result:
            pix=QPixmap(self.live_result['path']);self.live_image.setPixmap(pix.scaled(self.live_image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def roi_context(self):
        v=self.current_volume()
        return {'project':str(Path(v.project).resolve()),'volume_name':v.name,
                'signature':v.signature,'matrix':v.matrix,'grid':v.grid,'spacing':v.spacing,
                'logs':str(Path(self.logs.text()).expanduser().resolve()),
                'roi':[f.value() for f in self.pulse_roi_fields]}

    def roi_confirmed(self):
        try:return self.confirmed_roi_context is not None and self.confirmed_roi_context==self.roi_context()
        except ValueError:return False

    def invalidate_roi(self):
        self.confirmed_roi_context=None
        if hasattr(self,'roi_status'):self.roi_status.setText('ROI pendiente: seleccione la muestra antes de mostrar pulsos.')
        if hasattr(self,'pulse_image'):self.request_pulses()

    def confirm_roi(self):
        try:
            self.current_volume();self.get_pulse_settings(require_confirmed=False)
            self.confirmed_roi_context=self.roi_context()
        except ValueError as exc:self.error(str(exc));return
        self.roi_status.setText('ROI confirmada para este objeto y estos logs. Selección visual, no validación automática.')
        self.request_pulses()

    def choose_roi(self):
        try:self.current_volume()
        except ValueError as exc:self.error(str(exc));return
        logs=self.logs.text();layer=self.pulse_layer.value();v=self.current_volume()
        def done(overview):
            # The modal selector starts after the worker's finished signal.
            def select():
                try:
                    if self.current_volume() is not v or self.logs.text()!=logs:return
                except ValueError:return
                dialog=RoiDialog(overview,self)
                if dialog.exec() and dialog.roi:
                    for field,value in zip(self.pulse_roi_fields,dialog.roi):field.setValue(value)
                    self.confirm_roi()
            QTimer.singleShot(0,select)
        self.run_job(lambda progress,cancel:log_overview(logs,layer,cancel),done)

    def get_pulse_settings(self,require_confirmed=True):
        if require_confirmed and not self.roi_confirmed():
            raise ValueError('ROI pendiente: seleccione la muestra antes de mostrar pulsos.')
        xmin,xmax,ymin,ymax=[field.value() for field in self.pulse_roi_fields]
        extracted=self.hidden_settings.get('extracted','') or str(ROOT/'raw data/PhilipsNNApproach/rve_pipeline/data/layers')
        s=Settings(first=1,last=self.total_layers.value(),total_layers=self.total_layers.value(),
                   logs=self.logs.text(),extracted=extracted,xmin=xmin,xmax=xmax,ymin=ymin,ymax=ymax,language=self.language)
        s.validate(check_image_size=False);return s

    def request_pulses(self):
        self.pulse_request+=1;self.pulse_result=None
        if not self.roi_confirmed():
            self.pulse_timer.stop();self.pulse_image.clear()
            self.pulse_image.setText('ROI pendiente: seleccione la muestra antes de mostrar pulsos.')
            self.pulse_title.setText('Seleccione la ROI en el paso 2.');return
        self.pulse_image.clear();self.pulse_image.setText('Actualizando figura de pulsos…')
        self.pulse_title.setText('Log solicitado: capa %d'%self.pulse_layer.value())
        self.pulse_timer.start(180)

    def refresh_pulses(self):
        if self.worker is not None:self.pulse_timer.start(200);return
        try:s=self.get_pulse_settings()
        except ValueError as exc:self.pulse_image.setText(str(exc));return
        layer=self.pulse_layer.value();request=self.pulse_request
        key=self.pulse_cache_key(s,layer)
        def done(result):
            self.pulse_cache[key]=result
            if request!=self.pulse_request:return
            self.pulse_result=result;self.render_pulses()
            self.pulse_title.setText('Capa %d · %d puntos con láser encendido\n%s'%(layer,result['count'],{'ok':'Zona de la muestra en coordenadas de máquina.','empty_roi':'Sin pulsos en esta zona.','missing_log':'No se encontró el log de esta capa.'}[result['status']]))
        if key in self.pulse_cache:done(self.pulse_cache[key]);return
        output=Path(self.temp.name)/('pulsos_%d'%request)
        self.run_job(lambda progress,cancel:pulse_figure(layer,s,output,cancel),done)

    def pulse_cache_key(self,s,layer):
        sources=[Path(s.logs)/('Packet data for layer %d, laser 4.txt'%layer),Path(s.extracted)/('layer_%04d.npz'%layer)]
        stamps=tuple((str(p.resolve()),p.stat().st_mtime_ns,p.stat().st_size) if p.is_file() else (str(p.resolve()),None,None) for p in sources)
        return (layer,s.xmin,s.xmax,s.ymin,s.ymax,stamps,s.language)

    def render_pulses(self):
        if self.pulse_result:
            pix=QPixmap(self.pulse_result['path']);self.pulse_image.setPixmap(pix.scaled(self.pulse_image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def export_pulses(self):
        if self.worker is not None:return
        try:s=self.get_pulse_settings()
        except ValueError as exc:self.error(str(exc));return
        output=Path(self.output.text()).expanduser().resolve()/('pulsos_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
        self.export_running=True;self.export_progress.setRange(0,0);self.export_progress.setFormat('Preparando figuras de pulsos…')
        keys={layer:self.pulse_cache_key(s,layer) for layer in range(s.first,s.last+1)}
        def done(result):
            for layer,key in keys.items():
                if key==self.pulse_cache_key(s,layer):
                    self.pulse_cache[key]=json.loads((output/('layer_%04d_roi_points.json'%layer)).read_text(encoding='utf-8'))
            self.last_output=result;self.open_btn.setEnabled(True)
            self.export_progress.setFormat('%p% · %v/%m figuras · terminado')
            self.status.setText('Figuras de pulsos guardadas en '+result)
        self.run_job(lambda progress,cancel,counts:export_pulse_figures(s,output,progress,cancel,counts),done,with_counts=True)

    def build_3d(self):
        if self.worker is not None:return
        try:v=self.current_volume();s=self.get_settings();threshold=self.mesh_threshold.value()
        except Exception as e:self.error(str(e));return
        initialise=self.display_pending;preserve_contrast=self.preserve_loaded_contrast
        def work(progress,cancel):
            data=load_volume(v,CACHE,s.byte_order,progress,cancel)
            if cancel():raise Cancelled()
            levels=initial_display(data) if initialise else None
            progress('Construyendo superficie 3D reducida…')
            mesh=surface_mesh(data,v,levels[0] if levels else threshold)
            return mesh,levels
        def done(result):
            try:current=self.current_volume()
            except ValueError:return
            if current is not v:return
            mesh,levels=result
            if levels:
                self.mesh_threshold.setValue(levels[0])
                if not preserve_contrast:
                    for key,value in zip(['black','white'],levels[1:]):
                        self.fields[key].blockSignals(True)
                        self.fields[key].setValue(value)
                        self.fields[key].blockSignals(False)
                self.display_pending=False
                self.preserve_loaded_contrast=False
            vertices,faces,stride=mesh
            self.viewer.set_mesh(vertices,faces,v.name,stride);self.update_cut_plane();self.tabs.setCurrentIndex(0)
            self.status.setText('Objeto 3D cargado · arrastre para girar · el plano amarillo indica la capa seleccionada.')
            self.request_pulses()
        self.run_job(work,done)

    def preview(self):
        try:v=self.current_volume();s=self.get_settings();self.get_pulse_settings();layer=self.preview_layer.value()
        except Exception as e:self.error(str(e));return
        def work(progress,cancel):
            data=load_volume(v,CACHE,s.byte_order,progress,cancel)
            if cancel():raise Cancelled()
            progress('Extrayendo CT y leyendo disparos…')
            im,meta=sample(v,data,s,layer);x,y,source=shots(layer,specimen_settings(s),cancel)
            comp=Path(self.temp.name)/'comparison.png';ct=Path(self.temp.name)/'ct.png'
            comparison(im,meta,x,y,comp);Image.fromarray(visible(im,s)).save(str(ct))
            return dict(comparison=str(comp),ct=str(ct),meta=meta,count=len(x),source=source)
        def done(result):
            self.last_preview=result;self.tabs.setCurrentIndex(1);self.render_preview();self.update_cut_plane()
            self.status.setText('Capa %d → Z %.6f mm · %d disparos · %.1f%% del recorte dentro del volumen. Correspondencia pendiente de validación.'%(layer,result['meta']['ct_scene_z_mm'],result['count'],100*result['meta']['inside_volume_fraction']))
            if not result['source']:self.status.setText(self.status.text()+' No se encontró el log de esta capa.')
        self.run_job(work,done)

    def render_preview(self):
        if not self.last_preview:return
        key='ct' if self.preview_kind.currentIndex()==1 else 'comparison'
        pix=QPixmap(self.last_preview[key]);self.image.setPixmap(pix.scaled(self.image.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'preview_kind'):self.render_preview()
        if hasattr(self,'live_image'):self.render_live_ct()
        if hasattr(self,'pulse_image'):self.render_pulses()

    def export(self):
        if self.worker is not None:return
        try:
            v=self.current_volume();s=self.get_settings()
            if self.comparisons.isChecked():self.get_pulse_settings()
        except Exception as e:self.error(str(e));return
        base=Path(self.output.text()).expanduser().resolve()
        output=base/('capas_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
        with_comp=self.comparisons.isChecked()
        self.export_running=True
        self.export_progress.setRange(0,0);self.export_progress.setFormat('Preparando volumen…')
        def work(progress,cancel,counts):
            data=load_volume(v,CACHE,s.byte_order,progress,cancel)
            if cancel():raise Cancelled()
            return str(export_series(v,data,s,output,with_comp,progress,cancel,on_progress=counts))
        def done(result):
            self.last_output=result;self.open_btn.setEnabled(True)
            self.export_progress.setFormat('%p% · %v/%m capas procesadas · terminado')
            self.status.setText('Exportación terminada: '+result+' · correspondencia configurada, no validada independientemente.')
        self.run_job(work,done,with_counts=True)

    def cancel(self):
        if self.worker:self.worker.stop.set();self.status.setText('Cancelando al terminar la operación actual…')

    def open_output(self):
        if self.last_output:QDesktopServices.openUrl(QUrl.fromLocalFile(self.last_output))

    def open_reference(self):
        s=self.get_settings()
        if not s.reference_figures:self.error('Configure reference_figures en el JSON para abrir figuras existentes.');return
        path=Path(s.reference_figures)/('layer_%04d_roi_points.png'%self.preview_layer.value())
        if path.exists():QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))
        else:self.error('No hay figura existente para esa capa: '+str(path))

    def save_settings(self):
        try:s=self.get_settings()
        except Exception as e:self.error(str(e));return
        p,_=QFileDialog.getSaveFileName(self,'Guardar configuración',str(ROOT/'ct_export/gui_config.json'),'JSON (*.json)')
        if p:Path(p).write_text(json.dumps({'project':self.project.text(),'volume_name':self.objects.currentText(),'settings':s.__dict__,
                                          'roi_context':self.confirmed_roi_context if self.roi_confirmed() else None},indent=2))

    def load_settings(self):
        p,_=QFileDialog.getOpenFileName(self,'Cargar configuración',str(ROOT/'ct_export'),'JSON (*.json)')
        if not p:return
        self.apply_configuration(p)

    def apply_configuration(self,p):
        try:
            cfg=json.loads(Path(p).read_text(encoding='utf-8'));s=Settings(**cfg['settings']);s.validate();self.current_preset=s
            self.hidden_settings={key:getattr(s,key) for key in ['extracted','reference_figures','tx','ty','angle']}
            for field,value in zip(self.pulse_roi_fields,s.pulse_roi):field.setValue(value)
            for key,w in self.fields.items():w.setValue(s.expected_layer_step if key=='layer_step' and 'expected_layer_step' in cfg['settings'] else getattr(s,key))
            self.total_layers.setValue(s.total_layers)
            self.references=list(s.reference_pairs);self.reference_volume=None
            self.step_mode.model().item(2).setEnabled(bool(self.references))
            self.step_mode.setCurrentIndex({'domain':0,'expected':1,'calibrated':2}[s.step_mode])
            self.direction.setCurrentIndex(0 if s.direction==1 else 1)
            self.byte_order.setCurrentIndex(0 if s.byte_order=='little' else 1)
            self.pending_roi_context=cfg.get('roi_context')
            self.logs.setText(s.logs);self.project.setText(cfg['project']);self.restoring_config=True;self.desired_volume=cfg.get('volume_name','');self.inspect()
            self.preview_layer.setValue(1)
            self.heights_changed()
            self.banner.setText('Capas 1 a %d · origen en el extremo inicial del CT según el sentido elegido. Compruebe sentido, cobertura y alineación.'%self.total_layers.value())
            if self.references:
                self.reference_info.setText('Referencias: '+'; '.join('capa %d → Z %.6f mm'%(p['layer'],p['z_mm']) for p in self.references))
                self.banner.setText('Configuración con dos cortes identificados; comprobar la calibración con otra capa.')
        except Exception as e:self.error(str(e))

    def closeEvent(self,event):
        self.live_timer.stop()
        self.pulse_timer.stop()
        if self.worker:
            self.cancel();event.ignore();self.status.setText('Cancelando. Cierre la ventana cuando termine la operación actual.')
        else:self.temp.cleanup();event.accept()


if __name__=='__main__':
    app=QApplication(sys.argv);window=Window();window.show();sys.exit(app.exec())
