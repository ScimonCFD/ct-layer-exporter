import tempfile
import unittest
import json
import csv
from pathlib import Path
import numpy as np
import tifffile
from engine import Volume, Settings, sample, export_series, Cancelled, with_ct_origin, height_summary, with_domain_step, with_volume_xy, with_references


class GeometryTests(unittest.TestCase):
    def setUp(self):
        # Analytic intensity field: x + 10*y + 100*z at voxel indices.
        zz, yy, xx = np.indices((5, 5, 5))
        self.data = (xx+10*yy+100*zz).astype(np.uint16)
        self.v = Volume('synthetic.vgl', 'Volume', [5]*3, [1]*3,
                        np.eye(4).ravel().tolist(), [], 'test')
        self.s = Settings(first=1,last=2,anchor_layer=1,anchor_z=0,layer_step=1,
                          xmin=-1,xmax=1,ymin=-1,ymax=1,pixel=1,tx=0,ty=0,angle=0,
                          black=0,white=500,logs='/missing',extracted='/missing')

    def test_voxel_centers_and_interpolation(self):
        image, meta = sample(self.v,self.data,self.s,1)
        np.testing.assert_array_equal(image,[[227,228],[217,218]])
        self.assertEqual(meta['ct_scene_z_mm'],0)

    def test_rotation_and_translation(self):
        self.s.tx=10;self.s.ty=20;self.s.angle=90
        self.s.xmin=9;self.s.xmax=11;self.s.ymin=19;self.s.ymax=21
        image,_=sample(self.v,self.data,self.s,1)
        np.testing.assert_array_equal(image,[[228,218],[227,217]])

    def test_anchor_and_direction(self):
        self.s.anchor_layer=158;self.s.anchor_z=1.94;self.s.layer_step=.03
        self.assertAlmostEqual(self.s.z(158),1.94)
        self.assertAlmostEqual(self.s.z(159),1.97)
        self.s.direction=-1
        self.assertAlmostEqual(self.s.z(159),1.91)

    def test_auto_origin_does_not_reset_for_export_subset(self):
        self.s.layer_step=.03
        self.s.first=158;self.s.last=160
        auto=with_ct_origin(self.v,self.s)
        self.assertEqual(auto.anchor_layer,1)
        self.assertEqual(auto.z(1),-2)
        self.assertAlmostEqual(auto.z(158),-2+157*.03)
        self.assertEqual(auto.layer_step,.03)
        self.assertEqual(auto.origin_mode,'ct_boundary')

    def test_auto_origin_reverse_uses_other_ct_end(self):
        self.s.direction=-1
        auto=with_ct_origin(self.v,self.s)
        self.assertEqual(auto.z(1),2)
        self.assertEqual(auto.z(2),1)

    def test_domain_step_places_first_and_last_at_ct_endpoints(self):
        self.s.total_layers=766;self.s.expected_layer_step=.03
        auto=with_ct_origin(self.v,with_domain_step(self.v,self.s))
        self.assertAlmostEqual(auto.z(1),-2)
        self.assertAlmostEqual(auto.z(766),2)
        self.assertAlmostEqual(auto.layer_step,4/765)
        self.assertEqual(auto.expected_layer_step,.03)
        self.assertTrue(height_summary(self.v,auto)['mismatch'])
        auto.first=158;auto.last=160
        self.assertAlmostEqual(auto.z(158),-2+157*4/765)

    def test_height_warning_agreement_and_disagreement(self):
        self.s.total_layers=5;self.s.expected_layer_step=1
        summary=height_summary(self.v,self.s)
        self.assertEqual(summary['ct_extent_z_mm'],4)
        self.assertEqual(summary['intervals'],4)
        self.assertFalse(summary['mismatch'])
        self.s.expected_layer_step=.9
        self.assertTrue(height_summary(self.v,self.s)['mismatch'])

    def test_xy_envelope_comes_from_full_volume(self):
        self.s.xmin=-999;self.s.xmax=999
        auto=with_volume_xy(self.v,self.s)
        self.assertEqual((auto.xmin,auto.xmax,auto.ymin,auto.ymax),(-2.5,2.5,-2.5,2.5))
        self.assertEqual(auto.xy_extent_mode,'volume')

    def test_xy_envelope_applies_scene_and_machine_transforms(self):
        self.v.grid=[2,4,6]
        matrix=np.eye(4);matrix[:3,3]=[3,4,5]
        self.v.matrix=matrix.T.ravel().tolist()
        self.s.angle=90;self.s.tx=10;self.s.ty=20
        auto=with_volume_xy(self.v,self.s)
        np.testing.assert_allclose([auto.xmin,auto.xmax,auto.ymin,auto.ymax],[4,8,22,24])

    def test_two_references_fit_exact_positions_and_both_directions(self):
        forward=with_references(self.s,[{'layer':766,'z_mm':20.18},{'layer':158,'z_mm':1.94}])
        self.assertAlmostEqual(forward.z(158),1.94)
        self.assertAlmostEqual(forward.z(766),20.18)
        self.assertAlmostEqual(forward.layer_step,.03)
        self.assertEqual(forward.direction,1)
        reverse=with_references(self.s,[{'layer':158,'z_mm':18},{'layer':766,'z_mm':1}])
        self.assertEqual(reverse.direction,-1)
        self.assertAlmostEqual(reverse.z(766),1)
        self.assertAlmostEqual(reverse.z(158),18)

    def test_reference_fit_rejects_ambiguous_or_invalid_pairs(self):
        for pairs in [[],[{'layer':1,'z_mm':0},{'layer':1,'z_mm':1}],
                      [{'layer':1,'z_mm':0},{'layer':2,'z_mm':0}],
                      [{'layer':1,'z_mm':0},{'layer':999,'z_mm':1}]]:
            with self.assertRaises(ValueError):with_references(self.s,pairs)

    def test_outside_and_invalid(self):
        self.s.anchor_z=100
        with self.assertRaisesRegex(ValueError,'fuera del volumen'):sample(self.v,self.data,self.s,1)
        self.s.white=self.s.black
        with self.assertRaises(ValueError):self.s.validate()

    def test_export_missing_log_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'export'
            export_series(self.v,self.data,self.s,p,True,lambda s:None,lambda:False)
            with (p/'correspondencias.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),2)
            self.assertEqual(rows[0]['status'],'MAPPING_NOT_VALIDATED_LOG_MISSING')
            a=tifffile.imread(str(p/rows[0]['tiff']))
            np.testing.assert_array_equal(a,[[227,228],[217,218]])
            self.assertEqual(json.loads((p/'estado.json').read_text())['status'],'COMPLETE')
            with self.assertRaises(FileExistsError):
                export_series(self.v,self.data,self.s,p,False,lambda s:None,lambda:False)

    def test_cancellation_records_partial_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'export'
            with self.assertRaises(Cancelled):
                export_series(self.v,self.data,self.s,p,False,lambda s:None,lambda:True)
            self.assertEqual(json.loads((p/'estado.json').read_text())['status'],'CANCELLED')

    def test_comparison_filters_machine_roi_instead_of_ct_envelope(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'Packet data for layer 1, laser 4.txt').write_text('Demand X\tDemand Y\tDemand laser power (mean)\n-40\t42\t100\n0\t0\t100\n')
            self.s.logs=tmp;self.s.last=1;self.s.pulse_roi=[-42.2,-26.7,39,46]
            export_series(self.v,self.data,self.s,root/'out',True,lambda text:None,lambda:False)
            with (root/'out/correspondencias.csv').open() as f:row=next(csv.DictReader(f))
            self.assertEqual(row['shot_count'],'1')
            self.assertTrue((root/'out'/row['comparison']).is_file())

    def test_progress_counts_finished_rows_including_outside_planes(self):
        self.s.last=4
        events=[]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'export'
            def counted(done,total):
                events.append((done,total))
                if done:
                    with (p/'correspondencias.csv').open() as f:
                        self.assertEqual(len(list(csv.DictReader(f))),done)
            export_series(self.v,self.data,self.s,p,False,lambda s:None,lambda:False,on_progress=counted)
            self.assertEqual(events,[(0,4),(1,4),(2,4),(3,4),(4,4)])
            self.assertEqual(json.loads((p/'estado.json').read_text())['completed'],3)

    def test_cancelled_export_does_not_report_full_progress(self):
        events=[]
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(Cancelled):
                export_series(self.v,self.data,self.s,Path(tmp)/'export',False,lambda s:None,
                              lambda:len(events)>1,on_progress=lambda done,total:events.append((done,total)))
        self.assertEqual(events,[(0,2),(1,2)])


if __name__=='__main__':unittest.main()
