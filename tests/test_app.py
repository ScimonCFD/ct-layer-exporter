import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from engine import Volume, Settings


class LayerRangeGuiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        from app import Window
        with patch.dict(os.environ,{'CT_EXPORT_PRESET':''}):self.window=Window()
        self.path=str(Path('/tmp/synthetic.vgl').resolve())
        self.window.volumes=[Volume(self.path,'Volume',[5]*3,[1]*3,np.eye(4).ravel().tolist(),[],'test')]
        self.window.project.setText(self.path);self.window.loaded_path=self.path
        self.window.objects.addItem('Volume')

    def tearDown(self):self.window.close()

    def test_exports_one_to_total_without_reference_fields(self):
        w=self.window
        self.assertFalse({'first','last','anchor_layer','anchor_z'}&set(w.fields))
        self.assertFalse(hasattr(w,'origin_mode'))
        w.total_layers.setValue(20)
        s=w.get_settings()
        self.assertEqual((s.first,s.last,s.anchor_layer),(1,20,1))
        self.assertAlmostEqual(s.z(1),-2)
        self.assertAlmostEqual(s.z(20),2)
        w.preview_layer.setValue(20);w.total_layers.setValue(10)
        self.assertEqual(w.preview_layer.value(),10)
        self.assertEqual(w.get_settings().last,10)

    def test_old_reference_config_is_migrated_to_ct_origin(self):
        s=Settings(first=158,last=160,anchor_layer=158,anchor_z=1.94,total_layers=766)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'old.json'
            p.write_text(json.dumps({'project':self.path,'settings':s.__dict__}))
            with patch.object(self.window,'inspect'):
                self.window.apply_configuration(p)
            current=self.window.get_settings()
            self.assertEqual((current.first,current.last,current.anchor_layer),(1,766,1))
            self.assertEqual(current.anchor_z,-2)

    def test_xy_fields_are_read_only_and_ignore_old_crop(self):
        w=self.window
        self.assertFalse({'xmin','xmax','ymin','ymax','tx','ty','angle'}&set(w.fields))
        w.update_coverage()
        self.assertTrue(all(field.isReadOnly() for field in w.xy_fields.values()))
        self.assertEqual(w.get_settings().xmax,2.5)
        # Old clipping rectangle is deliberately not part of the new GUI.
        old=Settings(xmin=-1,xmax=1,ymin=-1,ymax=1,tx=10,ty=20)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'old.json';p.write_text(json.dumps({'project':self.path,'settings':old.__dict__}))
            with patch.object(w,'inspect'):w.apply_configuration(p)
        current=w.get_settings()
        self.assertEqual((current.xmin,current.xmax,current.ymin,current.ymax),(7.5,12.5,17.5,22.5))

    def test_threaded_export_updates_progress_to_requested_total(self):
        from PySide6.QtTest import QTest
        w=self.window;w.total_layers.setValue(3);w.fields['pixel'].setValue(1)
        w.comparisons.setChecked(False)
        with tempfile.TemporaryDirectory() as tmp:
            w.output.setText(tmp)
            with patch('app.load_volume',return_value=np.ones((5,5,5),dtype=np.uint16)),patch.object(w,'error') as errors:
                w.export()
                for _ in range(300):
                    if w.worker is None:break
                    QTest.qWait(10)
                self.assertIsNone(w.worker)
                errors.assert_not_called()
            self.assertEqual((w.export_progress.value(),w.export_progress.maximum()),(3,3))
            self.assertIn('terminado',w.export_progress.format())
            self.assertTrue((Path(w.last_output)/'estado.json').exists())

    def test_reference_panel_assigns_only_the_displayed_cut(self):
        from calibration import CalibrationPanel
        w=self.window;panel=CalibrationPanel(w)
        panel.z.setValue(-1);panel.layer.setValue(158)
        panel.assign_reference(0)
        self.assertIsNone(panel.pairs[0])
        panel.displayed_z=-1;panel.assign_reference(0)
        panel.z.setValue(2);panel.layer.setValue(766)
        panel.assign_reference(1)
        self.assertIsNone(panel.pairs[1])
        panel.displayed_z=2;panel.assign_reference(1)
        self.assertTrue(panel.apply.isEnabled())
        panel.apply_references()
        s=w.get_settings()
        self.assertEqual(s.step_mode,'calibrated')
        self.assertAlmostEqual(s.z(158),-1)
        self.assertAlmostEqual(s.z(766),2)
        self.assertFalse(w.direction.isEnabled())
        panel.close()

    def test_shared_z_updates_plane_and_original_ct_then_assigns_reference(self):
        from PySide6.QtTest import QTest
        w=self.window;w.fields['pixel'].setValue(1)
        w.viewer.ready=True
        with patch.object(w.viewer,'set_cut') as plane,patch('app.load_volume',return_value=np.full((5,5,5),5000,dtype=np.uint16)),patch.object(w,'error') as errors:
            w.slice_z.setValue(1)
            settings,layer=plane.call_args.args
            self.assertAlmostEqual(settings.z(layer),1)
            w.assign_live_reference(0)
            self.assertIsNone(w.pending_references[0])
            for _ in range(200):
                QTest.qWait(10)
                if w.live_result is not None:break
            errors.assert_not_called()
            self.assertIsNotNone(w.live_result)
            self.assertAlmostEqual(w.live_result['z'],1)
            self.assertFalse(w.live_image.pixmap().isNull())
            w.assign_layer.setValue(158);w.assign_live_reference(0)
            self.assertEqual(w.pending_references[0],{'layer':158,'z_mm':1})
            w.z_slider.setValue(500)
            self.assertIsNone(w.live_result)
            settings,layer=plane.call_args.args
            self.assertAlmostEqual(settings.z(layer),-1)
            w.live_timer.stop()
        w.viewer.ready=False

    def test_typed_z_moves_plane_when_confirmed(self):
        from PySide6.QtTest import QTest
        from PySide6.QtCore import Qt
        w=self.window
        with patch.object(w.viewer,'set_cut') as plane:
            previous_z=w.manual_z
            w.slice_z.setFocus();w.slice_z.selectAll()
            QTest.keyClicks(w.slice_z,'1.234567')
            self.assertEqual(w.manual_z,previous_z)
            QTest.mouseClick(w.go_z,Qt.LeftButton)
            settings,layer=plane.call_args.args
            self.assertAlmostEqual(settings.z(layer),1.234567)
            self.assertAlmostEqual(w.manual_z,1.234567)

    def test_pulse_layer_is_independent_of_ct_z_and_uses_machine_roi(self):
        import time
        from PySide6.QtTest import QTest
        w=self.window;w.slice_z.setValue(1.2)
        with tempfile.TemporaryDirectory() as tmp:
            log=Path(tmp)/'Packet data for layer 158, laser 4.txt'
            log.write_text('Demand X\tDemand Y\tDemand laser power (mean)\n-40\t42\t100\n0\t0\t100\n')
            w.logs.setText(tmp);w.pulse_layer.setValue(158)
            for field,value in zip(w.pulse_roi_fields,[-42.2,-26.7,39,46]):field.setValue(value)
            w.confirm_roi()
            with patch.object(w,'error') as errors:
                for _ in range(1000):
                    QTest.qWait(10);time.sleep(.005)
                    if w.pulse_result is not None and w.worker is None:break
                errors.assert_not_called()
            self.assertEqual(w.pulse_result['count'],1)
            self.assertEqual(w.assign_layer.value(),158)
            self.assertAlmostEqual(w.manual_z,1.2)
            self.assertEqual(w.preview_layer.value(),1)
            self.assertEqual(w.two_panels.count(),3)
            self.assertFalse(w.pulse_image.pixmap().isNull())

    def test_pulses_require_explicit_roi_and_edits_invalidate_confirmation(self):
        w=self.window
        self.assertFalse(w.roi_confirmed())
        with self.assertRaisesRegex(ValueError,'ROI pendiente'):w.get_pulse_settings()
        with patch.object(w,'run_job') as worker:
            w.request_pulses()
        worker.assert_not_called()
        self.assertIn('ROI pendiente',w.pulse_image.text())
        for field,value in zip(w.pulse_roi_fields,[10,20,30,40]):field.setValue(value)
        w.confirm_roi();w.pulse_timer.stop()
        self.assertTrue(w.roi_confirmed())
        w.pulse_roi_fields[0].setValue(11)
        self.assertFalse(w.roi_confirmed())
        w.confirm_roi();w.pulse_timer.stop()
        w.logs.setText('/tmp/another-build')
        self.assertFalse(w.roi_confirmed())

    def test_switching_object_invalidates_roi_even_if_native_cache_is_shared(self):
        w=self.window
        for field,value in zip(w.pulse_roi_fields,[10,20,30,40]):field.setValue(value)
        w.confirm_roi();w.pulse_timer.stop()
        self.assertTrue(w.roi_confirmed())
        v=w.volumes[0];matrix=np.array(v.matrix).reshape(4,4);matrix[3,2]=20
        w.volumes=[Volume(self.path,'Translated',v.grid,v.spacing,matrix.ravel().tolist(),[],v.signature)]
        w.object_changed()
        self.assertFalse(w.roi_confirmed())
        self.assertIsNone(w.pulse_result)

    def test_confirmed_roi_configuration_restores_only_for_matching_object(self):
        w=self.window
        for field,value in zip(w.pulse_roi_fields,[10,20,30,40]):field.setValue(value)
        w.confirm_roi();w.pulse_timer.stop()
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'config.json'
            with patch('app.QFileDialog.getSaveFileName',return_value=(str(path),'')):
                w.save_settings()
            cfg=json.loads(path.read_text());self.assertIsNotNone(cfg['roi_context'])
            v=w.volumes[0]
            def run(fn,done):done(fn(lambda text:None,lambda:False))
            with patch('app.QTimer.singleShot'),patch.object(w,'run_job',side_effect=run),patch('app.read_project',return_value=([v],[])):
                w.apply_configuration(path)
            self.assertTrue(w.roi_confirmed())
            # A saved ROI without an object binding (older configurations) is a suggestion only.
            cfg.pop('roi_context');path.write_text(json.dumps(cfg))
            with patch('app.QTimer.singleShot'),patch.object(w,'run_job',side_effect=run),patch('app.read_project',return_value=([v],[])):
                w.apply_configuration(path)
            self.assertFalse(w.roi_confirmed())

    def test_workflow_navigation_preserves_calibration_and_summarizes_export(self):
        w=self.window
        w.set_references([{'layer':101,'z_mm':-1},{'layer':766,'z_mm':2}])
        w.slice_z.setValue(1.2)
        before=w.get_settings().__dict__.copy()
        for step in range(5):
            w.step_buttons[step].click()
            self.assertEqual(w.workflow_pages.currentIndex(),step)
            self.assertEqual(w.workflow_step,step)
            self.assertEqual(sum(b.isChecked() for b in w.step_buttons),1)
            self.assertEqual(w.previous_step.isEnabled(),step>0)
            self.assertEqual(w.next_step.isEnabled(),step<4)
            self.assertEqual(w.compare_controls.isHidden(),step!=3)
            self.assertEqual(w.get_settings().__dict__,before)
            self.assertAlmostEqual(w.manual_z,1.2)
        self.assertIn('capa 101 → Z -1.000000 mm',w.export_summary.text())
        self.assertIn('capa 766 → Z 2.000000 mm',w.export_summary.text())
        w.previous_step.click();w.preview_layer.setValue(158)
        self.assertEqual(w.pulse_layer.value(),158)
        self.assertIsNone(w.manual_z)
        self.assertAlmostEqual(w.current_cut()[0].z(158),w.get_settings().z(158))

    def test_workflow_instructions_follow_selected_language(self):
        w=self.window
        with patch('app.save_language'):
            try:
                for code,prefix,next_label in [('en','Step 3 of 5','Next'),('it','Passo 3 di 5','Avanti')]:
                    w.language_selector.setCurrentIndex(w.language_selector.findData(code));w.go_to_step(2)
                    self.assertTrue(w.step_instruction.text().startswith(prefix))
                    self.assertEqual(w.next_step.text(),next_label)
                    self.assertEqual(w.workflow_step,2)
            finally:w.language_selector.setCurrentIndex(w.language_selector.findData('es'))

    def test_switching_object_clears_reference_calibration(self):
        w=self.window
        w.set_references([{'layer':158,'z_mm':-1},{'layer':766,'z_mm':2}])
        self.assertEqual(w.get_settings().step_mode,'calibrated')
        w.volumes=[Volume(self.path,'Other',[5]*3,[1]*3,np.eye(4).ravel().tolist(),[],'other')]
        w.object_changed()
        self.assertEqual(w.references,[])
        self.assertEqual(w.get_settings().step_mode,'domain')

    def test_new_oblique_volume_starts_at_centre_without_moving_layer_origin(self):
        w=self.window
        angle=np.pi/4;c,s=np.cos(angle),np.sin(angle)
        matrix=np.eye(4);matrix[1:3,1:3]=[[c,-s],[s,c]];matrix[2,3]=10
        w.volumes=[Volume(self.path,'Oblique',[5]*3,[1]*3,matrix.T.ravel().tolist(),[],'oblique')]
        w.object_changed()
        settings,layer=w.current_cut()
        self.assertAlmostEqual(settings.z(layer),10)
        self.assertAlmostEqual(w.get_settings().z(1),10-4/np.sqrt(2))
        w.preview_layer.setValue(101)
        self.assertIsNone(w.manual_z)
        settings,layer=w.current_cut()
        self.assertAlmostEqual(settings.z(layer),w.get_settings().z(101))

    def test_initial_mesh_adapts_display_and_manual_rebuild_preserves_it(self):
        w=self.window
        data=np.full((5,5,5),5900,dtype=np.uint16);data[1:4,1:4,1:4]=13000
        def run(fn,done):done(fn(lambda text:None,lambda:False))
        with patch.object(w,'run_job',side_effect=run),patch('app.load_volume',return_value=data),patch.object(w,'update_cut_plane'),patch.object(w,'request_pulses'):
            w.build_3d()
            self.assertTrue(w.viewer.ready)
            self.assertGreater(w.mesh_threshold.value(),5900)
            self.assertEqual((w.fields['black'].value(),w.fields['white'].value()),(5900,13000))
            w.mesh_threshold.setValue(10000);w.fields['black'].setValue(6000)
            w.build_3d()
            self.assertEqual(w.mesh_threshold.value(),10000)
            self.assertEqual(w.fields['black'].value(),6000)

    def test_initial_mesh_preserves_contrast_from_loaded_configuration(self):
        w=self.window;w.preserve_loaded_contrast=True
        w.fields['black'].setValue(5000);w.fields['white'].setValue(15000)
        data=np.full((5,5,5),5900,dtype=np.uint16);data[1:4,1:4,1:4]=13000
        with patch.object(w,'run_job',side_effect=lambda fn,done:done(fn(lambda text:None,lambda:False))),patch('app.load_volume',return_value=data),patch.object(w,'update_cut_plane'),patch.object(w,'request_pulses'):
            w.build_3d()
        self.assertEqual((w.fields['black'].value(),w.fields['white'].value()),(5000,15000))

    def test_mesh_result_for_previous_object_is_discarded(self):
        w=self.window;callbacks=[]
        with patch.object(w,'run_job',side_effect=lambda fn,done:callbacks.append(done)):
            w.build_3d()
        w.volumes=[Volume(self.path,'Other',[5]*3,[1]*3,np.eye(4).ravel().tolist(),[],'other')]
        with patch.object(w.viewer,'set_mesh') as mesh:
            callbacks[0]((None,None))
        mesh.assert_not_called()

    def test_two_reference_configuration_round_trip(self):
        w=self.window
        w.set_references([{'layer':158,'z_mm':-1},{'layer':766,'z_mm':2}])
        configured=w.get_settings()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'references.json'
            p.write_text(json.dumps({'project':self.path,'settings':configured.__dict__}))
            w.clear_references()
            with patch.object(w,'inspect'):w.apply_configuration(p)
            restored=w.get_settings()
            self.assertEqual(restored.reference_pairs,configured.reference_pairs)
            self.assertEqual(restored.step_mode,'calibrated')
            self.assertAlmostEqual(restored.z(158),-1)
            self.assertAlmostEqual(restored.z(766),2)


if __name__=='__main__':unittest.main()
