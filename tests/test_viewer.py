import unittest
import os
import numpy as np
from engine import Volume
from viewer import surface_mesh, VolumeViewer, initial_display


class SurfaceTests(unittest.TestCase):
    def test_initial_display_adapts_to_high_background_and_preserves_data(self):
        data=np.full((17,17,17),5900,dtype=np.uint16)
        data[4:13,4:13,4:13]=13000
        data[0,0,0]=800  # A dark outlier must not select the background surface.
        original=data.copy()
        threshold,black,white=initial_display(data)
        self.assertGreater(threshold,5900)
        self.assertLess(threshold,13000)
        self.assertEqual((black,white),(5900,13000))
        np.testing.assert_array_equal(data,original)
        volume=Volume('synthetic','block',[17]*3,[1]*3,np.eye(4).ravel().tolist(),[],'test')
        vertices,faces,_=surface_mesh(data,volume,threshold)
        self.assertGreater(len(faces),100)
        np.testing.assert_allclose((vertices.min(0)+vertices.max(0))/2,0,atol=.01)

    def test_initial_display_supports_different_intensity_scales(self):
        for background,material in [(0,1000),(2700,8000),(5900,13000)]:
            data=np.full((9,9,9),background,dtype=np.uint16)
            data[2:7,2:7,2:7]=material
            threshold,black,white=initial_display(data)
            self.assertTrue(background<threshold<material)
            self.assertLess(black,white)

    def test_initial_display_rejects_constant_volume(self):
        with self.assertRaises(ValueError):initial_display(np.zeros((5,5,5),dtype=np.uint16))

    def test_mesh_uses_scene_transform_and_voxel_centers(self):
        z,y,x=np.indices((17,17,17))
        data=(1000*((x-8)**2+(y-8)**2+(z-8)**2<25)).astype(np.uint16)
        matrix=np.eye(4);matrix[:3,3]=[10,20,30]
        volume=Volume('synthetic','sphere',[17]*3,[.5]*3,matrix.T.ravel().tolist(),[],'test')
        vertices,faces,stride=surface_mesh(data,volume,500)
        np.testing.assert_allclose((vertices.min(0)+vertices.max(0))/2,[10,20,30],atol=.001)
        self.assertGreater(len(faces),100)
        self.assertEqual(stride,1)

    def test_invalid_threshold(self):
        volume=Volume('synthetic','blank',[5]*3,[1]*3,np.eye(4).ravel().tolist(),[],'test')
        with self.assertRaises(ValueError):surface_mesh(np.zeros((5,5,5)),volume,100)


class InteractionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def setUp(self):
        self.viewer=VolumeViewer();self.viewer.resize(700,550);self.viewer.show()
        vertices=np.array([[0.,0.,0.],[2.,0.,0.],[0.,3.,0.],[0.,0.,4.]])
        faces=np.array([[0,1,2],[0,1,3],[0,2,3],[1,2,3]])
        self.viewer.set_mesh(vertices,faces,'test',1)
        self.app.processEvents()

    def tearDown(self):self.viewer.close()

    def test_drag_starting_in_canvas_margin_rotates(self):
        from PySide6.QtCore import Qt,QPoint
        from PySide6.QtTest import QTest
        canvas=self.viewer.canvas
        self.assertFalse(self.viewer.axes.bbox.contains(4,canvas.height()-4))
        before=(self.viewer.axes.elev,self.viewer.axes.azim)
        QTest.mousePress(canvas,Qt.LeftButton,Qt.NoModifier,QPoint(4,4))
        QTest.mouseMove(canvas,QPoint(64,34))
        QTest.mouseRelease(canvas,Qt.LeftButton,Qt.NoModifier,QPoint(64,34))
        self.assertNotEqual(before,(self.viewer.axes.elev,self.viewer.axes.azim))
        self.assertIsNone(self.viewer._drag_position)

    def test_wheel_in_margin_zooms_both_directions_preserving_center(self):
        from PySide6.QtCore import Qt,QPoint,QPointF
        from PySide6.QtGui import QWheelEvent
        def limits():
            ax=self.viewer.axes
            return np.array([ax.get_xlim3d(),ax.get_ylim3d(),ax.get_zlim3d()])
        def wheel(delta):
            e=QWheelEvent(QPointF(4,4),QPointF(4,4),QPoint(),QPoint(0,delta),Qt.NoButton,Qt.NoModifier,Qt.NoScrollPhase,False)
            self.app.sendEvent(self.viewer.canvas,e)
        original=limits();wheel(120);closer=limits()
        self.assertTrue(np.all(np.ptp(closer,axis=1)<np.ptp(original,axis=1)))
        np.testing.assert_allclose(closer.mean(1),original.mean(1))
        wheel(-120);np.testing.assert_allclose(limits(),original)

    def test_repeated_zoom_remains_bounded(self):
        for _ in range(100):self.viewer.zoom(20)
        spans=np.array([np.ptp(self.viewer.axes.get_xlim3d()),np.ptp(self.viewer.axes.get_ylim3d()),np.ptp(self.viewer.axes.get_zlim3d())])
        np.testing.assert_allclose(spans/self.viewer._initial_spans,.001,rtol=1e-6)


if __name__=='__main__':unittest.main()
