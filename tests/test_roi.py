import csv
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from engine import Cancelled
from roi import log_overview, RoiDialog


class OverviewTests(unittest.TestCase):
    def make_log(self,root):
        path=Path(root)/'Packet data for layer 158, laser 4.txt'
        with path.open('w',newline='') as f:
            w=csv.writer(f,delimiter='\t')
            w.writerow(['Demand X','Demand Y','Demand laser power (mean)'])
            w.writerows([[-40,42,100],[15,-20,100],[80,90,100],[-200,-200,0]])

    def test_overview_includes_other_specimens_and_limits_only_display_points(self):
        with tempfile.TemporaryDirectory() as root:
            self.make_log(root)
            result=log_overview(root,158,limit=1)
            self.assertEqual(result['count'],3)
            self.assertEqual(result['bounds'],[-40,80,-20,90])
            self.assertEqual(result['points'].shape,(1,2))
            np.testing.assert_array_equal(result['points'],log_overview(root,158,limit=1)['points'])

    def test_overview_cancellation_and_missing_source(self):
        with tempfile.TemporaryDirectory() as root:
            self.make_log(root)
            with self.assertRaises(Cancelled):log_overview(root,158,lambda:True)
            with self.assertRaises(FileNotFoundError):log_overview(root,159)


class RegionSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication
        cls.app=QApplication.instance() or QApplication([])

    def test_selection_normalises_corners_and_requires_explicit_acceptance(self):
        overview={'points':np.array([[-40,42],[15,-20],[80,90]]),'count':3,'bounds':[-40,80,-20,90],'layer':158}
        dialog=RoiDialog(overview)
        self.assertIsNone(dialog.roi);self.assertFalse(dialog.use.isEnabled())
        dialog.selected(SimpleNamespace(xdata=20,ydata=30),SimpleNamespace(xdata=10,ydata=-5))
        self.assertEqual(dialog.roi,[10,20,-5,30])
        self.assertTrue(dialog.use.isEnabled())
        self.assertEqual(dialog.result(),0)
        dialog.use.click();self.assertEqual(dialog.result(),1)
        dialog.close()
