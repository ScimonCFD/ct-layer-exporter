import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from i18n import translate, set_language, CATALOG, _PRINTF


class CatalogueTests(unittest.TestCase):
    def test_all_translations_preserve_format_arguments(self):
        for source,translations in CATALOG.items():
            for target in translations.values():
                self.assertEqual(_PRINTF.findall(source),_PRINTF.findall(target),source)

    def test_formatted_nested_and_composed_messages(self):
        self.assertEqual(translate('Exportando capa 70 (70/766)','en'),'Exporting layer 70 (70/766)')
        self.assertEqual(translate('Referencias: capa 101 → Z 0.350000 mm; capa 766 → Z 20.100000 mm','it'),
                         'Riferimenti: strato 101 → Z 0.350000 mm; strato 766 → Z 20.100000 mm')
        self.assertEqual(translate('Capa 158 · 15436 puntos con láser encendido\nZona de la muestra en coordenadas de máquina.','en'),
                         'Layer 158 · 15436 laser-on points\nSpecimen region in machine coordinates.')


class LanguageGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        from app import Window
        self.tmp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{'CT_EXPORT_UI_LANGUAGE':'es','CT_EXPORT_UI_PREFERENCES':str(Path(self.tmp.name)/'ui.json'),'CT_EXPORT_PRESET':''})
        self.env.start();self.window=Window()

    def tearDown(self):
        self.window.close();self.env.stop();self.tmp.cleanup();set_language('es')

    def test_switching_updates_static_dynamic_and_progress_without_changing_data(self):
        from PySide6.QtGui import QPixmap
        w=self.window
        w.manual_z=1.94;w.slice_z.setValue(1.94)
        w.pending_references=[{'layer':101,'z_mm':.35},{'layer':766,'z_mm':20.1}]
        w.status.setText('Exportando capa 70 (70/766)')
        w.export_progress.setFormat('%p% · %v/%m capas procesadas');w.export_progress.setValue(20)
        w.live_image.setPixmap(QPixmap(20,20))
        before=[w.total_layers.value(),w.manual_z,w.pending_references.copy(),w.step_mode.currentData(),w.direction.currentData(),w.logs.text()]
        for code,button,status in [('en','Export layers','Exporting layer 70 (70/766)'),('it','Esporta strati','Esportazione strato 70 (70/766)'),('es','Exportar capas','Exportando capa 70 (70/766)')]:
            w.language_selector.setCurrentIndex(w.language_selector.findData(code))
            self.assertEqual(w.export_btn.text(),button)
            self.assertEqual(w.status.text(),status)
            self.assertEqual(w.export_progress.value(),20)
            self.assertFalse(w.live_image.pixmap().isNull())
            self.assertEqual([w.total_layers.value(),w.manual_z,w.pending_references,w.step_mode.currentData(),w.direction.currentData(),w.logs.text()],before)
        w.language_selector.setCurrentIndex(w.language_selector.findData('it'))
        w.status.setText('Exportando capa 71 (71/766)')
        self.assertEqual(w.status.text(),'Esportazione strato 71 (71/766)')

    def test_language_preference_is_loaded_on_next_start(self):
        from app import Window
        self.window.language_selector.setCurrentIndex(self.window.language_selector.findData('en'))
        self.assertEqual(json.loads((Path(self.tmp.name)/'ui.json').read_text())['language'],'en')
        del os.environ['CT_EXPORT_UI_LANGUAGE']
        other=Window()
        try:
            self.assertEqual(other.language,'en')
            self.assertEqual(other.export_btn.text(),'Export layers')
        finally:other.close()
