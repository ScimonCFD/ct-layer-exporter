"""CT scene resampling and comparisons. VGL support: unmasked UInt16 gzip stacks.

Does not execute VGSTUDIO, apply analysis masks, or certify CT/print registration.
"""
import csv
import hashlib
import json
import re
import zlib
import gzip
import os
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict, replace, field
from pathlib import Path

import numpy as np
import tifffile
from PIL import Image
from scipy.ndimage import map_coordinates
from i18n import translate
from runtime_paths import workspace_root, default_cache

ROOT = workspace_root()
CACHE = Path(os.environ.get('CT_EXPORT_CACHE', default_cache()))


def val(obj, name, default=''):
    p = obj.find("./property[@name='%s']" % name)
    return ' '.join(' '.join(p.itertext()).split()) if p is not None else default


@dataclass
class Volume:
    project: str
    name: str
    grid: list
    spacing: list
    matrix: list
    files: list
    signature: str


@dataclass
class Settings:
    first: int = 1
    last: int = 100
    anchor_layer: int = 1
    anchor_z: float = 0
    layer_step: float = .03
    direction: int = 1
    xmin: float = -10
    xmax: float = 10
    ymin: float = -10
    ymax: float = 10
    pixel: float = .015913
    tx: float = 0
    ty: float = 0
    angle: float = 0
    black: float = 2700
    white: float = 8000
    byte_order: str = 'little'
    logs: str = str(ROOT / 'raw data')
    reference_figures: str = ''
    extracted: str = ''
    origin_mode: str = 'reference'
    total_layers: int = 766
    expected_layer_step: float = .03
    step_mode: str = 'expected'
    xy_extent_mode: str = 'configured'
    reference_pairs: list = field(default_factory=list)
    pulse_roi: list = field(default_factory=lambda: [-42.2,-26.7,39.0,46.0])
    language: str = 'es'

    def validate(self, check_image_size=True):
        numbers = [v for v in asdict(self).values() if isinstance(v, (int, float))]
        if not all(np.isfinite(numbers)):
            raise ValueError('Los parámetros deben ser finitos.')
        if not 1 <= self.first <= self.last or self.last-self.first > 10000:
            raise ValueError('Rango de capas inválido (máximo 10001).')
        if self.xmax <= self.xmin or self.ymax <= self.ymin:
            raise ValueError('El recorte X/Y debe tener dimensiones positivas.')
        if self.pixel <= 0 or self.layer_step <= 0 or self.white <= self.black:
            raise ValueError('Paso y contraste inválidos.')
        if self.direction not in [-1, 1] or self.byte_order not in ['little', 'big']:
            raise ValueError('Sentido u orden de bytes inválido.')
        if self.total_layers < 2 or self.expected_layer_step <= 0 or self.step_mode not in ['expected','domain','calibrated']:
            raise ValueError('Número total de capas o espesor esperado inválido.')
        if check_image_size and (self.xmax-self.xmin)*(self.ymax-self.ymin)/self.pixel**2 > 16000000:
            raise ValueError('Demasiados píxeles: aumente el paso de imagen.')

    def z(self, layer):
        return self.anchor_z + self.direction*(layer-self.anchor_layer)*self.layer_step


def scene_z_range(volume):
    """Bounds of voxel centers, not the first physical printed material."""
    dims=np.array(volume.grid);spacing=np.array(volume.spacing)
    half=(dims-1)*spacing/2
    corners=np.array([[x,y,z,1] for x in [-half[0],half[0]] for y in [-half[1],half[1]] for z in [-half[2],half[2]]])
    world=corners@np.array(volume.matrix).reshape(4,4)
    return float(world[:,2].min()),float(world[:,2].max())


def with_ct_origin(volume,settings):
    lo,hi=scene_z_range(volume)
    # Always attach CT origin to log layer 1, even when exporting a subset.
    return replace(settings,anchor_layer=1,anchor_z=lo if settings.direction==1 else hi,origin_mode='ct_boundary')


def height_summary(volume,settings):
    """Endpoint convention: N planes span N-1 intervals."""
    if settings.total_layers < 2:
        raise ValueError('Se necesitan al menos dos capas para distribuir los extremos.')
    lo,hi=scene_z_range(volume)
    calculated=(hi-lo)/(settings.total_layers-1)
    expected=settings.expected_layer_step
    return {'ct_z_min_mm':lo,'ct_z_max_mm':hi,'ct_extent_z_mm':hi-lo,
            'total_layers':settings.total_layers,'intervals':settings.total_layers-1,
            'calculated_step_mm':calculated,'expected_step_mm':expected,
            'difference_mm':calculated-expected,
            'difference_percent':100*(calculated-expected)/expected,
            'mismatch':abs(calculated-expected)>max(1e-6,expected*1e-6),
            'convention':'N plane centers span N-1 intervals; volume bounds, not segmented material'}


def with_domain_step(volume,settings):
    summary=height_summary(volume,settings)
    return replace(settings,layer_step=summary['calculated_step_mm'],step_mode='domain')


def with_references(settings,pairs):
    """Two user-identified cuts define Z = intercept + slope * log layer."""
    if len(pairs)!=2:
        raise ValueError('Asigne exactamente dos referencias.')
    parsed=[]
    for p in pairs:
        layer=p['layer'];z=float(p['z_mm'])
        if not np.isfinite(layer) or int(layer)!=layer or not 1<=layer<=settings.total_layers or not np.isfinite(z):
            raise ValueError('Referencia inválida: revise número de capa y posición CT.')
        parsed.append({'layer':int(layer),'z_mm':z})
    parsed.sort(key=lambda p:p['layer'])
    a,b=parsed
    if a['layer']==b['layer']:
        raise ValueError('Las referencias deben tener números de capa distintos.')
    slope=(b['z_mm']-a['z_mm'])/(b['layer']-a['layer'])
    if abs(slope)<1e-9:
        raise ValueError('Las referencias deben estar en posiciones Z distintas.')
    return replace(settings,anchor_layer=a['layer'],anchor_z=a['z_mm'],layer_step=abs(slope),
                   direction=1 if slope>0 else -1,origin_mode='two_references',
                   step_mode='calibrated',reference_pairs=parsed)


def with_volume_xy(volume,settings):
    """Full-volume XY envelope, optionally mapped into machine coordinates."""
    half=np.array(volume.grid)*np.array(volume.spacing)/2
    corners=np.array([[x,y,z,1] for x in [-half[0],half[0]] for y in [-half[1],half[1]] for z in [-half[2],half[2]]])
    scene=corners@np.array(volume.matrix).reshape(4,4)
    angle=np.radians(settings.angle)
    rotation=np.array([[np.cos(angle),-np.sin(angle)],[np.sin(angle),np.cos(angle)]])
    machine=scene[:,:2]@rotation.T+[settings.tx,settings.ty]
    return replace(settings,xmin=float(machine[:,0].min()),xmax=float(machine[:,0].max()),
                   ymin=float(machine[:,1].min()),ymax=float(machine[:,1].max()),xy_extent_mode='volume')


def read_project(path):
    """Read direct scene volume links, preserving each object's own transform."""
    path = Path(path).resolve()
    raw = path.read_bytes()
    xml = zlib.decompressobj(31).decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
    root = ET.fromstring(xml)
    objects = {o.get('id'): o for o in root.iter('object') if o.get('id')}
    def resolve(node):
        return objects.get(node.get('id')) if node.tag == 'objectref' else node
    volumes = []
    errors = []
    scene = next((o for o in root.iter('object') if o.get('class') == 'VGLScene'), None)
    if scene is None:
        raise ValueError('El proyecto no contiene VGLScene.')
    prop = scene.find("./property[@name='VolumeRenderObjectList']")
    if prop is None:
        raise ValueError('No hay volúmenes en la escena.')
    for link in prop.findall('objectlink'):
        linked = [resolve(n) for n in link if n.tag in ['object', 'objectref']]
        linked = [n for n in linked if n is not None]
        vol = next((n for n in linked if n.get('class') == 'VGLVolumeRenderObject'), None)
        transform = next((n for n in linked if n.get('class') == 'VGLTransform'), None)
        if vol is None:
            continue
        name = val(vol, 'Name', 'Volumen')
        try:
            mask = vol.find("./property[@name='SampleMask']/objectlink")
            if mask is not None and any(n.tag in ['object', 'objectref'] for n in mask):
                raise ValueError('Objeto con máscara: seleccione el volumen completo; no se aplican máscaras VG')
            gridprop = vol.find("./property[@name='SampleGrid']/objectlink")
            grid = next(resolve(n) for n in gridprop if n.tag in ['object', 'objectref'])
            dims = [int(x) for x in val(grid, 'GridSize').split()]
            spacing = [float(x) for x in val(grid, 'SamplingDistance').split()]
            if len(dims) != 4 or dims[3] != 1 or min(dims[:3]) <= 0:
                raise ValueError('Dimensiones no admitidas')
            if val(grid, 'SampleDataType') != 'UInt16':
                raise ValueError('Solo se admite UInt16')
            if len(spacing) != 3 or min(spacing) <= 0:
                raise ValueError('Resolución inválida')
            if any(abs(float(x)) > 1e-7 for x in val(grid, 'Origin', '0 0 0').split()):
                raise ValueError('Origen de rejilla distinto de cero: requiere adaptación')
            matrix = [float(x) for x in val(transform, 'TransformMatrix').split()] if transform is not None else []
            if len(matrix) != 16:
                raise ValueError('Transformación de escena no disponible')
            records = []
            for o in grid.iter('object'):
                if o.get('class') != 'VGLSampleGridImportGZIP':
                    continue
                filename = val(o, 'FileName').replace('\\', '/')
                if '[vg-data]' not in filename:
                    raise ValueError('Los datos deben estar recogidos en [vg-data] junto al VGL')
                if val(o, 'HeaderSkip', '0 0 0 0') != '0 0 0 0':
                    raise ValueError('Cabecera de volumen no admitida')
                info = o.find("./property[@name='ImportSettingsFileInfo']//object[@class='VGLVolumeImportSettings::FileInfo']")
                if info is None or [int(x) for x in val(info, 'GridSize').split()] != dims[:2]+[1, 1]:
                    raise ValueError('Cada gzip debe ser un corte XY completo')
                m = info.find("./property[@name='TransformMatrixList']/matrix4")
                if m is None:
                    raise ValueError('Falta posición de un corte')
                im = np.array([float(x) for x in m.text.split()]).reshape(4, 4).T
                if not np.allclose(im[:3, :3], np.diag(spacing), rtol=2e-4, atol=1e-7):
                    raise ValueError('Rejilla nativa oblicua o no uniforme no admitida')
                f = path.parent / filename[filename.index('[vg-data]'):]
                records.append((float(im[2, 3]), str(f)))
            records.sort()
            files = [f for _, f in records]
            if len(files) != dims[2] or len(set(files)) != len(files):
                raise ValueError('Número de cortes incompatible con el volumen')
            if len(files) > 1 and not np.allclose(np.diff([z for z, _ in records]), spacing[2], rtol=.001, atol=1e-6):
                raise ValueError('Cortes ausentes o espaciado irregular')
            if not all(Path(f).is_file() for f in files):
                raise ValueError('Faltan archivos gzip junto al proyecto')
            fingerprints = [(Path(f).stat().st_size, Path(f).stat().st_mtime_ns) for f in files]
            sig = hashlib.sha256(raw + json.dumps([files, dims, spacing, fingerprints]).encode()).hexdigest()[:20]
            volumes.append(Volume(str(path), name, dims[:3], spacing, matrix, files, sig))
        except (ValueError, TypeError, StopIteration, AttributeError) as exc:
            errors.append('%s: %s' % (name, exc))
    if not volumes:
        raise ValueError('No hay volúmenes compatibles.\n' + '\n'.join(errors))
    return volumes, errors


class Cancelled(Exception):
    pass


def load_volume(volume, cache_dir, byte_order, progress=lambda s: None, cancel=lambda: False):
    nx, ny, nz = volume.grid
    # Existing tested Print7 cache can be reused only for the exact source layout.
    known = Path(os.environ.get('CT_EXPORT_CACHE_MANIFEST', '/nonexistent'))
    reuse = Path(os.environ.get('CT_EXPORT_NATIVE_CACHE', '/nonexistent'))
    if byte_order == 'little' and known.exists() and reuse.exists():
        cfg = json.loads(known.read_text(encoding='utf-8'))
        if (Path(cfg['project']).name == Path(volume.project).name and [str((ROOT / f).resolve()) for f in cfg['files']] == volume.files and cfg['grid'] == volume.grid and
                cfg['spacing'] == volume.spacing and all(Path(f).stat().st_mtime_ns <= reuse.stat().st_mtime_ns for f in volume.files)):
            a = np.load(str(reuse), mmap_mode='r', allow_pickle=False)
            if a.shape == (nz, ny, nx) and a.dtype == np.dtype('<u2'):
                return a
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / (volume.signature + '_' + byte_order + '.npy')
    if path.exists():
        a = np.load(str(path), mmap_mode='r', allow_pickle=False)
        expected = np.dtype('<u2' if byte_order == 'little' else '>u2')
        if a.shape != (nz, ny, nx) or a.dtype != expected:
            raise ValueError('Caché incompatible: ' + str(path))
        return a
    tmp = path.with_suffix('.partial.npy')
    dtype = '<u2' if byte_order == 'little' else '>u2'
    arr = np.lib.format.open_memmap(str(tmp), mode='w+', dtype=dtype, shape=(nz, ny, nx))
    try:
        for k, source in enumerate(volume.files):
            if cancel():
                raise Cancelled()
            with gzip.open(source, 'rb') as f:
                data = f.read(nx*ny*2+1)
            if len(data) != nx*ny*2:
                raise ValueError('Tamaño descomprimido incorrecto: ' + source)
            arr[k] = np.frombuffer(data, dtype=dtype).reshape(ny, nx)
            if k % 25 == 0:
                progress('Leyendo volumen: %d/%d' % (k+1, nz))
        arr.flush()
    finally:
        del arr
    tmp.replace(path)
    return np.load(str(path), mmap_mode='r', allow_pickle=False)


def sample(volume, data, settings, layer):
    settings.validate()
    s = settings
    xs = np.arange(s.xmin+s.pixel/2, s.xmax, s.pixel)
    ys = np.arange(s.ymax-s.pixel/2, s.ymin, -s.pixel)
    xx, yy = np.meshgrid(xs, ys)
    a = np.radians(s.angle)
    rotation = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    xy = (np.stack([xx, yy], -1)-[s.tx, s.ty]) @ rotation
    world = np.stack([xy[..., 0].ravel(), xy[..., 1].ravel(), np.full(xx.size, s.z(layer)), np.ones(xx.size)])
    matrix = np.array(volume.matrix).reshape(4, 4).T
    native = np.linalg.inv(matrix) @ world
    extent = np.array(volume.grid)*volume.spacing
    ijk = (native[:3]+extent[:, None]/2)/np.array(volume.spacing)[:, None]-.5
    inside = np.all((ijk >= 0) & (ijk <= (np.array(volume.grid)-1)[:, None]), axis=0)
    if not np.any(inside):
        raise ValueError('El plano/recorte está completamente fuera del volumen (capa %d).' % layer)
    im = map_coordinates(data, ijk[::-1], order=1, prefilter=False, mode='constant', cval=0).reshape(xx.shape)
    meta = {'layer': int(layer), 'ct_scene_z_mm': s.z(layer), 'inside_volume_fraction': float(inside.mean()),
            'pixel_mm': s.pixel, 'x_first_center_mm': float(xs[0]), 'y_first_center_mm': float(ys[0]),
            'status': 'USER_CONFIGURED_MAPPING_NOT_INDEPENDENTLY_VALIDATED', 'source_project': volume.project,
            'volume': volume.name, 'settings': asdict(settings), 'interpolation': 'linear',
            'height_summary':height_summary(volume,settings)}
    return im, meta


def visible(image, s):
    return np.clip((image.astype(np.float32)-s.black)/(s.white-s.black)*255, 0, 255).astype(np.uint8)


def shots(layer, settings, cancel=lambda:False):
    """Use cached coordinates only for the original logs and original cached ROI."""
    s = settings
    cached = Path(s.extracted) / ('layer_%04d.npz' % layer)
    if (s.extracted and Path(s.logs).resolve() == (ROOT/'raw data').resolve() and
            s.xmin >= -42.45 and s.xmax <= -26.45 and s.ymin >= 38.75 and s.ymax <= 46.25 and cached.exists()):
        with np.load(str(cached), allow_pickle=False) as d:
            x, y, power = d['x'], d['y'], d['power']
            mask = (power > 0) & (x >= s.xmin) & (x <= s.xmax) & (y >= s.ymin) & (y <= s.ymax)
            return x[mask], y[mask], str(cached)
    source = Path(s.logs) / ('Packet data for layer %d, laser 4.txt' % layer)
    if not source.is_file():
        return np.array([]), np.array([]), ''
    xs, ys = [], []
    with source.open(newline='',encoding='utf-8-sig') as f:
        for index,row in enumerate(csv.DictReader(f, delimiter='\t')):
            if index%10000==0 and cancel():raise Cancelled()
            x, y = float(row['Demand X']), float(row['Demand Y'])
            if s.xmin <= x <= s.xmax and s.ymin <= y <= s.ymax and float(row['Demand laser power (mean)']) > 0:
                xs.append(x); ys.append(y)
    return np.array(xs), np.array(ys), str(source)


def specimen_settings(settings):
    roi=settings.pulse_roi
    if len(roi)!=4 or not np.all(np.isfinite(roi)):
        raise ValueError('ROI inválida: indique cuatro coordenadas finitas.')
    result=replace(settings,xmin=roi[0],xmax=roi[1],ymin=roi[2],ymax=roi[3])
    # Pixel limits concern CT resampling, not the size of the machine ROI.
    if result.xmin>=result.xmax or result.ymin>=result.ymax:
        raise ValueError('El recorte X/Y debe tener dimensiones positivas.')
    return result


def comparison(image, meta, x, y, path):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    s = Settings(**meta['settings'])
    fig = Figure(figsize=(13, 3.8), dpi=110)
    canvas = FigureCanvasAgg(fig)
    axs = fig.subplots(1, 2)
    extent = [s.xmin, s.xmin+image.shape[1]*s.pixel, s.ymax-image.shape[0]*s.pixel, s.ymax]
    axs[0].imshow(visible(image, s), cmap='gray', vmin=0, vmax=255, extent=extent)
    axs[1].scatter(x,y,s=.5,c='black',alpha=.65)
    roi=specimen_settings(s)
    # Separate coordinate frames: a Z calibration is not an X/Y registration.
    width=max(s.xmax-s.xmin,roi.xmax-roi.xmin)
    height=max(s.ymax-s.ymin,roi.ymax-roi.ymin)
    for ax, title, bounds in zip(axs, ['CT','Coordenadas demandadas en log'],[s,roi]):
        title=translate(title,s.language)
        cx,cy=(bounds.xmin+bounds.xmax)/2,(bounds.ymin+bounds.ymax)/2
        ax.set_title(title);ax.set_xlim(cx-width/2,cx+width/2);ax.set_ylim(cy-height/2,cy+height/2)
        ax.set_aspect('equal')
    axs[0].set_xlabel(translate('CT X (mm)',s.language));axs[0].set_ylabel(translate('CT Y (mm)',s.language))
    axs[1].set_xlabel(translate('Máquina X (mm)',s.language));axs[1].set_ylabel(translate('Máquina Y (mm)',s.language))
    fig.suptitle(translate('Capa %d — CT Z=%.4f mm — correspondencia configurada, pendiente de validación',s.language) % (meta['layer'], meta['ct_scene_z_mm']), fontsize=10)
    fig.tight_layout()
    canvas.print_png(str(path))
    fig.clear()


def export_series(volume, data, s, output, with_comparisons, progress, cancel, on_progress=lambda done,total:None):
    s.validate()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    for d in ['PNG', 'TIFF16'] + (['comparaciones'] if with_comparisons else []):
        (output/d).mkdir()
    (output/'configuracion.json').write_text(json.dumps({'volume': asdict(volume), 'settings': asdict(s), 'height_summary':height_summary(volume,s), 'status': 'RUNNING'}, indent=2))
    completed = 0
    total=s.last-s.first+1
    on_progress(0,total)
    try:
        with (output/'correspondencias.csv').open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['layer', 'ct_z_mm', 'status', 'png', 'tiff', 'shot_source', 'shot_count', 'comparison', 'inside_fraction'])
            writer.writeheader()
            for layer in range(s.first, s.last+1):
                if cancel():
                    raise Cancelled()
                progress('Exportando capa %d (%d/%d)' % (layer, layer-s.first+1, total))
                row = dict(layer=layer, ct_z_mm=s.z(layer), status='MAPPING_NOT_VALIDATED', png='', tiff='', shot_source='', shot_count='', comparison='', inside_fraction='')
                try:
                    im, meta = sample(volume, data, s, layer)
                except ValueError as exc:
                    if 'completamente fuera' not in str(exc):
                        raise
                    row['status'] = 'OUTSIDE_CT_VOLUME'
                    writer.writerow(row); f.flush()
                    on_progress(layer-s.first+1,total)
                    continue
                name = 'capa_%04d' % layer
                png, tif = 'PNG/'+name+'.png', 'TIFF16/'+name+'.tif'
                tifffile.imwrite(str(output/tif), im, photometric='minisblack', compression='deflate', description=json.dumps(meta))
                Image.fromarray(visible(im, s)).save(str(output/png))
                row.update(png=png, tiff=tif, inside_fraction=meta['inside_volume_fraction'])
                if with_comparisons:
                    x, y, source = shots(layer, specimen_settings(s), cancel)
                    row.update(shot_source=source, shot_count=len(x))
                    if source:
                        comp = 'comparaciones/'+name+'.png'
                        comparison(im, meta, x, y, output/comp)
                        row['comparison'] = comp
                    else:
                        row['status'] = 'MAPPING_NOT_VALIDATED_LOG_MISSING'
                writer.writerow(row); f.flush(); completed += 1
                on_progress(layer-s.first+1,total)
    except BaseException as exc:
        (output/'estado.json').write_text(json.dumps({'status': 'CANCELLED' if isinstance(exc, Cancelled) else 'FAILED', 'completed': completed, 'message': str(exc)}, indent=2))
        raise
    (output/'estado.json').write_text(json.dumps({'status': 'COMPLETE', 'completed': completed, 'requested': s.last-s.first+1}, indent=2))
    return output
