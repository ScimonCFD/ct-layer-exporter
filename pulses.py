"""Reconstruct laser-on demand coordinates in a machine-space specimen ROI."""
import csv
import json
from dataclasses import asdict
from pathlib import Path

from engine import Cancelled, shots
from i18n import translate


def pulse_figure(layer,settings,output,cancel=lambda:False):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    if cancel():raise Cancelled()
    settings.validate(check_image_size=False)
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    x,y,source=shots(layer,settings,cancel)
    if cancel():raise Cancelled()
    fig=Figure(figsize=(6,5),dpi=130);canvas=FigureCanvasAgg(fig);ax=fig.subplots()
    ax.scatter(x,y,s=.6,c='#2186bc',linewidths=0)
    ax.set(xlim=(settings.xmin,settings.xmax),ylim=(settings.ymin,settings.ymax),
           xlabel=translate('Demand X (mm)',settings.language),ylabel=translate('Demand Y (mm)',settings.language),title=translate('Capa %d · %d puntos con láser encendido',settings.language)%(layer,len(x)))
    ax.set_aspect('equal');ax.grid(alpha=.25)
    if not source:ax.text(.5,.5,translate('Log no encontrado',settings.language),transform=ax.transAxes,ha='center')
    elif not len(x):ax.text(.5,.5,translate('Sin pulsos en esta zona',settings.language),transform=ax.transAxes,ha='center')
    fig.tight_layout()
    path=output/('layer_%04d_roi_points.png'%layer);canvas.print_png(str(path));fig.clear()
    result={'layer':layer,'count':len(x),'source':source,'path':str(path),
            'status':'missing_log' if not source else ('ok' if len(x) else 'empty_roi'),
            'roi_machine_mm':[settings.xmin,settings.xmax,settings.ymin,settings.ymax]}
    path.with_suffix('.json').write_text(json.dumps(result,indent=2))
    return result


def export_pulse_figures(settings,output,progress=lambda text:None,cancel=lambda:False,on_progress=None):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    (output/'settings.json').write_text(json.dumps({'settings':asdict(settings),
        'meaning':'Laser-on Demand X/Y log samples; not measured melt geometry or independently identified pulses.'},indent=2))
    total=settings.last-settings.first+1
    with (output/'layers.csv').open('w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=['layer','count','status','source','path']);writer.writeheader()
        for i,layer in enumerate(range(settings.first,settings.last+1),1):
            if cancel():raise Cancelled()
            progress('Reconstruyendo pulsos: capa %d (%d/%d)…'%(layer,i,total))
            result=pulse_figure(layer,settings,output,cancel)
            writer.writerow({key:result[key] for key in writer.fieldnames});f.flush()
            if on_progress:on_progress(i,total)
    return str(output)
