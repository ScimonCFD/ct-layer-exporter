import csv
import json
import tempfile
import unittest
from pathlib import Path
from engine import Settings, Cancelled
from pulses import pulse_figure, export_pulse_figures


class PulseTests(unittest.TestCase):
    def write_log(self,folder,layer):
        path=Path(folder)/('Packet data for layer %d, laser 4.txt'%layer)
        with path.open('w',newline='') as f:
            writer=csv.writer(f,delimiter='\t')
            writer.writerow(['Demand X','Demand Y','Demand laser power (mean)'])
            writer.writerows([[-40,42,100],[-39,43,100],[0,0,100],[-41,42,0]])

    def test_series_filters_sample_and_reports_missing_and_empty_layers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.write_log(root,1)
            (root/'Packet data for layer 2, laser 4.txt').write_text('Demand X\tDemand Y\tDemand laser power (mean)\n0\t0\t100\n')
            s=Settings(logs=tmp,first=1,last=3,xmin=-42.2,xmax=-26.7,ymin=39,ymax=46)
            counts=[];out=root/'figures'
            export_pulse_figures(s,out,on_progress=lambda n,total:counts.append((n,total)))
            with (out/'layers.csv').open() as f:rows=list(csv.DictReader(f))
            self.assertEqual([r['status'] for r in rows],['ok','empty_roi','missing_log'])
            self.assertEqual([int(r['count']) for r in rows],[2,0,0])
            self.assertEqual(counts,[(1,3),(2,3),(3,3)])
            self.assertEqual(len(list(out.glob('*.png'))),3)
            self.assertEqual(json.loads((out/'layer_0001_roi_points.json').read_text())['roi_machine_mm'],[-42.2,-26.7,39,46])

    def test_cancellation_keeps_completed_figures_and_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);self.write_log(root,1);self.write_log(root,2)
            s=Settings(logs=tmp,first=1,last=2,xmin=-42.2,xmax=-26.7,ymin=39,ymax=46)
            completed=[]
            with self.assertRaises(Cancelled):
                export_pulse_figures(s,root/'out',cancel=lambda:bool(completed),on_progress=lambda n,total:completed.append(n))
            self.assertTrue((root/'out/layer_0001_roi_points.png').is_file())
            self.assertFalse((root/'out/layer_0002_roi_points.png').exists())
            with (root/'out/layers.csv').open() as f:self.assertEqual(len(list(csv.DictReader(f))),1)
