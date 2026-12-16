"""Decimated scene-space isosurface and an interactive cut-plane viewer."""
import numpy as np
from skimage.measure import marching_cubes
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PySide6.QtWidgets import QWidget, QVBoxLayout
from PySide6.QtCore import Qt, QEvent


from i18n import translate


def initial_display(data, max_axis=128):
    """Estimate display levels from a bounded sample, without altering CT data."""
    stride=max(1,int(np.ceil(max(data.shape)/max_axis)))
    coarse=np.asarray(data[::stride,::stride,::stride])
    lo,hi=float(coarse.min()),float(coarse.max())
    if hi <= lo:
        raise ValueError('El umbral 3D debe estar entre %.1f y %.1f.'%(lo,hi))
    # Otsu's between-class variance separates air/background from material.
    hist,edges=np.histogram(coarse,bins=256,range=(lo,hi))
    centres=(edges[:-1]+edges[1:])/2
    weight=np.cumsum(hist,dtype=float)
    moment=np.cumsum(hist*centres)
    denominator=weight[:-1]*(weight[-1]-weight[:-1])
    score=np.full(len(denominator),-1.,dtype=float)
    valid=denominator>0
    score[valid]=(moment[-1]*weight[:-1][valid]-moment[:-1][valid]*weight[-1])**2/denominator[valid]
    # Use the middle of an equally good plateau (e.g. a two-level volume).
    best=np.flatnonzero(np.isclose(score,score.max(),rtol=1e-10,atol=0))
    threshold=float(centres[best[len(best)//2]])
    black,white=map(float,np.percentile(coarse,[1,99.5]))
    if white<=black:black,white=lo,hi
    return threshold,black,white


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
        self._drag_position=None
        self._initial_spans=None
        self.canvas.installEventFilter(self)
        self.canvas.setMouseTracking(True)
        self.axes.text2D(.08,.5,'Cargue un objeto CT para ver su superficie.',transform=self.axes.transAxes,color='white')
        self._localized_texts=None;self.retranslate()

    def retranslate(self):
        if self._localized_texts is None:
            artists=list(self.axes.texts)+[self.axes.title,self.axes.xaxis.label,self.axes.yaxis.label,self.axes.zaxis.label]
            self._localized_texts=[(artist,artist.get_text()) for artist in artists]
        for artist,source in self._localized_texts:artist.set_text(translate(source))
        self.canvas.draw_idle()

    def eventFilter(self,watched,event):
        # Qt coordinates cover the whole canvas, including the margins outside
        # the Matplotlib axes. Consume handled events to avoid double rotation.
        if watched is self.canvas and self.ready:
            kind=event.type()
            if kind==QEvent.MouseButtonPress and event.button()==Qt.LeftButton:
                self._drag_position=event.position()
                self.canvas.setCursor(Qt.ClosedHandCursor)
                event.accept();return True
            if kind==QEvent.MouseMove and self._drag_position is not None:
                position=event.position();delta=position-self._drag_position
                self._drag_position=position
                elevation=float(np.clip(self.axes.elev+delta.y()*.4,-89.9,89.9))
                self.axes.view_init(elev=elevation,azim=self.axes.azim-delta.x()*.4)
                self.canvas.draw_idle();event.accept();return True
            if kind==QEvent.MouseButtonRelease and event.button()==Qt.LeftButton:
                self._drag_position=None;self.canvas.unsetCursor()
                event.accept();return True
            if kind in [QEvent.Hide,QEvent.WindowDeactivate]:
                self._drag_position=None;self.canvas.unsetCursor()
            if kind==QEvent.Wheel:
                steps=event.angleDelta().y()/120
                if not steps:steps=event.pixelDelta().y()/40
                self.zoom(steps);event.accept();return True
        return super().eventFilter(watched,event)

    def zoom(self,steps):
        """Wheel up zooms in about the current view center, preserving aspect."""
        if not self.ready or not steps:return
        bounds=np.array([self.axes.get_xlim3d(),self.axes.get_ylim3d(),self.axes.get_zlim3d()])
        centers=bounds.mean(axis=1);spans=np.abs(bounds[:,1]-bounds[:,0])
        factor=1.2**(-float(np.clip(steps,-20,20)))
        target=spans*factor
        scale=target/self._initial_spans
        factor*=max(1.,1e-3/float(scale.min()))
        factor*=min(1.,1e3/float((spans*factor/self._initial_spans).max()))
        half=spans*factor/2
        self.axes.set_xlim3d(centers[0]-half[0],centers[0]+half[0])
        self.axes.set_ylim3d(centers[1]-half[1],centers[1]+half[1])
        self.axes.set_zlim3d(centers[2]-half[2],centers[2]+half[2])
        self.canvas.draw_idle()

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
        self._localized_texts=None;self.retranslate()
        for axis in [ax.xaxis,ax.yaxis,ax.zaxis]:axis.set_pane_color((.12,.14,.17,1))
        # Matplotlib's built-in drag handler only works inside the axes.
        ax.disable_mouse_rotation()
        self._drag_position=None
        self._initial_spans=np.array([np.ptp(ax.get_xlim3d()),np.ptp(ax.get_ylim3d()),np.ptp(ax.get_zlim3d())])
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
