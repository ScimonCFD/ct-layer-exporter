"""Decimated scene-space isosurface and an interactive cut-plane viewer."""
import numpy as np
from skimage.measure import marching_cubes
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PySide6.QtWidgets import QWidget, QVBoxLayout


def surface_mesh(data, volume, threshold, max_axis=128):
    """Preview only: downsample without changing exported voxel data."""
    stride=max(1,int(np.ceil(max(data.shape)/max_axis)))
    coarse=np.asarray(data[::stride,::stride,::stride],dtype=np.float32)
    if not float(coarse.min()) < threshold < float(coarse.max()):
        raise ValueError('El umbral 3D debe estar entre %.1f y %.1f.'%(coarse.min(),coarse.max()))
    vertices,faces,_,_=marching_cubes(coarse,level=threshold,step_size=2,allow_degenerate=False)
    # Marching cubes returns Z,Y,X sample indices, not physical coordinates.
    extent=np.array(volume.grid)*np.array(volume.spacing)
    native=(vertices[:,::-1]*stride+.5)*np.array(volume.spacing)-extent/2
    homogeneous=np.column_stack([native,np.ones(len(native))])
    matrix=np.array(volume.matrix).reshape(4,4).T
    world=(homogeneous@matrix.T)[:,:3]
    return world,faces,stride


class VolumeViewer(QWidget):
    def __init__(self):
        super().__init__()
        self.figure=Figure(figsize=(6,5),facecolor='#20242a')
        self.canvas=FigureCanvasQTAgg(self.figure)
        self.axes=self.figure.add_subplot(111,projection='3d',facecolor='#20242a')
        layout=QVBoxLayout(self);layout.setContentsMargins(0,0,0,0)
        layout.addWidget(NavigationToolbar2QT(self.canvas,self));layout.addWidget(self.canvas)
        self.plane=None;self.ready=False
        self.axes.text2D(.08,.5,'Cargue un objeto CT para ver su superficie.',transform=self.axes.transAxes,color='white')

    def set_mesh(self,vertices,faces,label,stride):
        ax=self.axes;ax.clear()
        triangles=vertices[faces]
        normal=np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0])
        normal/=np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1e-12)
        light=np.array([.3,-.5,.8]);light/=np.linalg.norm(light)
        intensity=.45+.55*np.abs(normal@light)
        colors=np.column_stack([.52*intensity,.74*intensity,.95*intensity,np.ones(len(faces))])
        ax.add_collection3d(Poly3DCollection(triangles,facecolors=colors,edgecolors='none'))
        lo=vertices.min(0);hi=vertices.max(0);margin=np.maximum((hi-lo)*.08,.05)
        ax.set_xlim(lo[0]-margin[0],hi[0]+margin[0]);ax.set_ylim(lo[1]-margin[1],hi[1]+margin[1]);ax.set_zlim(lo[2]-margin[2],hi[2]+margin[2])
        ax.set_box_aspect(np.maximum(hi-lo,.01));ax.view_init(elev=22,azim=-65)
        ax.set_xlabel('Escena X (mm)',color='white');ax.set_ylabel('Escena Y (mm)',color='white');ax.set_zlabel('Escena Z (mm)',color='white')
        ax.tick_params(colors='#d9e2ef',labelsize=8)
        ax.set_title('%s · vista reducida 1:%d'%(label,stride),color='white',fontsize=10)
        for axis in [ax.xaxis,ax.yaxis,ax.zaxis]:axis.set_pane_color((.12,.14,.17,1))
        self.plane=None;self.ready=True;self.canvas.draw_idle()

    def set_cut(self,settings,layer):
        if not self.ready:return
        if self.plane is not None:self.plane.remove()
        s=settings
        corners=np.array([[s.xmin,s.ymin],[s.xmax,s.ymin],[s.xmax,s.ymax],[s.xmin,s.ymax]])
        angle=np.radians(s.angle);rotation=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
        scene=(corners-[s.tx,s.ty])@rotation
        points=np.column_stack([scene,np.full(4,s.z(layer))])
        self.plane=Poly3DCollection([points],facecolors='#ffc857',edgecolors='#ffd87a',alpha=.35,linewidths=1)
        self.axes.add_collection3d(self.plane)
        self.canvas.draw_idle()
