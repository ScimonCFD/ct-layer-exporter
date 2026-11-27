"""Keep source UI strings so changing language never changes application data."""
from PySide6 import QtWidgets as W
from PySide6.QtCore import QTranslator, QLibraryInfo
from i18n import translate


def install_qt_language(language):
    app=W.QApplication.instance()
    previous=getattr(app,'_ct_qt_translator',None)
    if previous is not None:app.removeTranslator(previous)
    translator=QTranslator(app)
    if translator.load('qtbase_'+language,QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(translator)
    app._ct_qt_translator=translator


class QLabel(W.QLabel):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._source_text=args[0] if args and isinstance(args[0],str) else ''
        self.retranslate()
    def setText(self,text):
        self._source_text=text;super().setText(translate(text))
    def clear(self):self._source_text='';super().clear()
    def setPixmap(self,pixmap):self._source_text='';super().setPixmap(pixmap)
    def retranslate(self):
        if self.text() or self._source_text:super().setText(translate(self._source_text))


class QProgressBar(W.QProgressBar):
    def setFormat(self,text):self._source_format=text;super().setFormat(translate(text))
    def retranslate(self):
        if hasattr(self,'_source_format'):super().setFormat(translate(self._source_format))


class QFileDialog(W.QFileDialog):
    @staticmethod
    def getOpenFileName(parent,caption,*args,**kwargs):return W.QFileDialog.getOpenFileName(parent,translate(caption),*args,**kwargs)
    @staticmethod
    def getSaveFileName(parent,caption,*args,**kwargs):return W.QFileDialog.getSaveFileName(parent,translate(caption),*args,**kwargs)
    @staticmethod
    def getExistingDirectory(parent,caption,*args,**kwargs):return W.QFileDialog.getExistingDirectory(parent,translate(caption),*args,**kwargs)


class QMessageBox(W.QMessageBox):
    @staticmethod
    def warning(parent,title,text,*args,**kwargs):return W.QMessageBox.warning(parent,translate(title),translate(text),*args,**kwargs)


def _static(obj,key,value,setter):
    source=obj.property('i18n_'+key)
    if source is None:source=value;obj.setProperty('i18n_'+key,source)
    setter(translate(source))


def retranslate(root):
    _static(root,'title',root.windowTitle(),root.setWindowTitle)
    for obj in root.findChildren(W.QWidget):
        if hasattr(obj,'retranslate'):obj.retranslate()
        elif isinstance(obj,(W.QLabel,W.QAbstractButton)):
            _static(obj,'text',obj.text(),obj.setText)
        if isinstance(obj,W.QGroupBox):_static(obj,'title',obj.title(),obj.setTitle)
        if obj.toolTip() or obj.property('i18n_tooltip') is not None:
            _static(obj,'tooltip',obj.toolTip(),obj.setToolTip)
        if isinstance(obj,W.QComboBox) and not obj.property('language_selector') and not obj.property('i18n_data_items'):
            previous=obj.blockSignals(True)
            for index in range(obj.count()):
                _static(obj,'item_%d'%index,obj.itemText(index),lambda text,i=index:obj.setItemText(i,text))
            obj.blockSignals(previous)
        if isinstance(obj,W.QTabWidget):
            for index in range(obj.count()):
                _static(obj,'tab_%d'%index,obj.tabText(index),lambda text,i=index:obj.setTabText(i,text))
