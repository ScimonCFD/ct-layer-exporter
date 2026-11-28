# Build from the repository root: pyinstaller packaging/windows/ct-layer-exporter.spec
from pathlib import Path
root=Path(SPECPATH).resolve().parents[1]
a=Analysis([str(root/'launcher.py')],pathex=[str(root)],
    binaries=[],datas=[(str(root/'translations.json'),'.')],
    hiddenimports=['matplotlib.backends.backend_qtagg','matplotlib.backends.backend_agg',
                   'scipy.ndimage','skimage.measure','PIL.TiffImagePlugin','tifffile'],
    hookspath=[],hooksconfig={'matplotlib':{'backends':['QtAgg','Agg']}},runtime_hooks=[],
    excludes=['PyQt5','PyQt6','PySide2'],noarchive=False)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='CTLayerExporter',
        debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='CTLayerExporter')
