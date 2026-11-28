"""Create a documentation figure from an existing export and its original log.

The exported CT PNG is displayed without resampling or a new contrast mapping.
The log is filtered using the specimen ROI saved in that export's configuration.
No X/Y registration, mirroring or fitted overlay is performed.
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from PIL import Image
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.patches import Rectangle
from engine import Settings, shots


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def create_comparison(export,layer,output,logs=None):
    export=Path(export);output=Path(output)
    config_path=export/'configuracion.json'
    config=json.loads(config_path.read_text(encoding='utf-8'))
    settings=Settings(**config['settings']);settings.validate()
    if any(abs(value)>1e-12 for value in (settings.tx,settings.ty,settings.angle)):
        raise ValueError('This example expects an export in CT scene coordinates, without a saved X/Y transform.')
    with (export/'correspondencias.csv').open(newline='',encoding='utf-8-sig') as f:
        row=next((r for r in csv.DictReader(f) if int(r['layer'])==layer),None)
    if row is None or not row['png']:raise ValueError('This layer has no exported CT PNG.')
    z=float(row['ct_z_mm'])
    if not math.isclose(z,settings.z(layer),abs_tol=1e-8):raise ValueError('CSV Z differs from the saved calibration.')
    png_path=export/row['png']
    with Image.open(png_path) as image:
        if image.mode!='L':raise ValueError('Expected an unmodified greyscale export PNG.')
        ct=np.asarray(image).copy()
    roi=settings.pulse_roi
    if len(roi)!=4:raise ValueError('The saved specimen ROI must contain four bounds.')
    pulse_settings=replace(settings,xmin=roi[0],xmax=roi[1],ymin=roi[2],ymax=roi[3],
                           logs=str(logs) if logs is not None else settings.logs,extracted='')
    pulse_settings.validate()
    x,y,source=shots(layer,pulse_settings)
    if not source:raise FileNotFoundError('The original machine log for this layer was not found.')
    if not len(x):raise ValueError('No laser-on positions were found inside the saved specimen ROI.')
    # Pixel-edge coordinates match engine.sample's descending-Y sampling grid.
    extent=[settings.xmin,settings.xmin+ct.shape[1]*settings.pixel,
            settings.ymax-ct.shape[0]*settings.pixel,settings.ymax]
    width=max(extent[1]-extent[0],roi[1]-roi[0])+1.0
    height=max(extent[3]-extent[2],roi[3]-roi[2])+1.4
    fig=Figure(figsize=(14,6),dpi=180,facecolor='#f4f7fb');canvas=FigureCanvasAgg(fig)
    axes=fig.subplots(1,2);fig.subplots_adjust(left=.07,right=.97,bottom=.19,top=.74,wspace=.18)
    fig.text(.055,.94,'LAYER %d'%layer,fontsize=11,weight='bold',color='#177b8a')
    fig.text(.055,.875,'Machine-log laser positions and exported CT',fontsize=22,weight='bold',color='#142d43')
    fig.text(.055,.817,'User-saved calibration  |  CT Z = %.6f mm  |  Regular spacing = %.3f µm'%(z,settings.layer_step*1000),fontsize=11,color='#486075')
    left,right=axes
    left.set_facecolor('white');left.scatter(x,y,s=1.3,c='#167ca6',linewidths=0,alpha=.8)
    left.add_patch(Rectangle((roi[0],roi[2]),roi[1]-roi[0],roi[3]-roi[2],fill=False,
                             edgecolor='#bd8a34',linewidth=1,linestyle='--'))
    left.set_title('LOG · %s laser-on positions'%format(len(x),','),loc='left',fontsize=12,weight='bold',pad=12,color='#142d43')
    left.set_xlabel('Machine Demand X (mm)');left.set_ylabel('Machine Demand Y (mm)');left.grid(alpha=.16)
    right.set_facecolor('#050505');right.imshow(ct,cmap='gray',vmin=0,vmax=255,
        extent=extent,origin='upper',interpolation='nearest')
    right.set_title('CT · existing exported PNG',loc='left',fontsize=12,weight='bold',pad=12,color='#142d43')
    right.set_xlabel('CT scene X (mm)');right.set_ylabel('CT scene Y (mm)')
    centres=[((roi[0]+roi[1])/2,(roi[2]+roi[3])/2),((extent[0]+extent[1])/2,(extent[2]+extent[3])/2)]
    for ax,(cx,cy) in zip(axes,centres):
        ax.set_xlim(cx-width/2,cx+width/2);ax.set_ylim(cy-height/2,cy+height/2)
        ax.set_aspect('equal');ax.tick_params(labelsize=9,colors='#486075')
        for spine in ax.spines.values():spine.set_edgecolor('#b6c7d5')
    fig.text(.055,.075,'Same layer number and display scale in millimetres; separate coordinate frames.',fontsize=11,color='#142d43',weight='bold')
    fig.text(.055,.035,'No X/Y registration or overlay applied. The displayed CT pixels and contrast are taken directly from the saved export.',fontsize=10,color='#486075')
    output.parent.mkdir(parents=True,exist_ok=True);canvas.print_png(str(output));fig.clear()
    metadata={
        'layer':layer,'ct_scene_z_mm':z,'regular_spacing_mm':settings.layer_step,
        'reference_pairs':settings.reference_pairs,'specimen_roi_machine_mm':roi,
        'laser_on_point_count':int(len(x)),
        'point_filter':'Demand laser power (mean) > 0; Demand X/Y within the saved specimen ROI',
        'source_export':export.name,'source_ct_png':row['png'],'source_log':Path(source).name,
        'source_ct_png_sha256':digest(png_path),'source_log_sha256':digest(source),
        'export_configuration_sha256':digest(config_path),
        'ct_png_shape_pixels':list(ct.shape),'ct_pixel_spacing_mm':settings.pixel,
        'ct_pixel_edge_extent_mm':extent,'display_black':settings.black,'display_white':settings.white,
        'display_scale':'Equal millimetre scale, independently centred in each coordinate frame',
        'ct_image_processing':'None; existing 8-bit export PNG displayed directly',
        'xy_registration_applied':False,'mapping_status':row['status'],
        'interpretation':'Visual comparison only; not an independently validated layer match or geometric registration.'}
    output.with_suffix('.json').write_text(json.dumps(metadata,indent=2)+'\n',encoding='utf-8')
    return metadata


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',required=True,type=Path,help='Existing capas_<timestamp> export directory')
    parser.add_argument('--layer',type=int,default=158)
    parser.add_argument('--logs',type=Path,help='Override the log directory saved in the export')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.output is None:args.output=Path('docs/images')/('layer-%04d-comparison.png'%args.layer)
    meta=create_comparison(args.export,args.layer,args.output,args.logs)
    print('Created %s: layer %d, Z %.6f mm, %d laser-on positions.'%(args.output,meta['layer'],meta['ct_scene_z_mm'],meta['laser_on_point_count']))


if __name__=='__main__':main()
