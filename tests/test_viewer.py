import unittest
import numpy as np
from engine import Volume
from viewer import surface_mesh


class SurfaceTests(unittest.TestCase):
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


if __name__=='__main__':unittest.main()
