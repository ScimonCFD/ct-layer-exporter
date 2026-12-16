"""Entry point for the installed application and its Windows build smoke test."""
import json
import os
import sys
import traceback
from pathlib import Path
from runtime_paths import workspace_root


def main():
    workspace=workspace_root();workspace.mkdir(parents=True,exist_ok=True)
    os.environ.setdefault('CT_EXPORT_WORKSPACE',str(workspace))
    os.environ.setdefault('MPLCONFIGDIR',str(workspace/'ct_export/cache/matplotlib'))
    if '--smoke-test' in sys.argv:
        target=Path(sys.argv[sys.argv.index('--smoke-test')+1])
        os.environ['QT_QPA_PLATFORM']='offscreen'
        os.environ['CT_EXPORT_UI_PREFERENCES']=str(target.with_suffix('.preferences.json'))
        os.environ['CT_EXPORT_UI_LANGUAGE']='es'
        try:
            from app import QApplication,Window
            from engine import Settings,Volume,sample
            from pulses import pulse_figure
            from viewer import surface_mesh
            from roi import log_overview,RoiDialog
            from version import __version__
            import numpy as np
            app=QApplication([]);window=Window()
            labels={}
            for language in ['en','it','es']:
                window.language_selector.setCurrentIndex(window.language_selector.findData(language))
                labels[language]=window.export_btn.text()
            assert labels=={'en':'Export layers','it':'Esporta strati','es':'Exportar capas'}
            for step in range(5):window.go_to_step(step)
            data=np.zeros((9,9,9),dtype=np.uint16);data[2:7,2:7,2:7]=5000
            volume=Volume('synthetic.vgl','Smoke test',[9]*3,[1]*3,np.eye(4).ravel().tolist(),[],'smoke')
            settings=Settings(xmin=-4,xmax=4,ymin=-4,ymax=4,pixel=1,logs=str(target.parent/'missing'))
            image,_=sample(volume,data,settings,1);assert image.max()==5000
            vertices,faces,stride=surface_mesh(data,volume,3900)
            window.viewer.set_mesh(vertices,faces,'Smoke test',stride)
            window.viewer.set_cut(settings,1);window.viewer.canvas.draw()
            pulse_figure(1,settings,target.parent/'smoke-figures')
            logs=target.parent/'smoke-logs';logs.mkdir(exist_ok=True)
            (logs/'Packet data for layer 1, laser 4.txt').write_text('Demand X\tDemand Y\tDemand laser power (mean)\n-40\t42\t100\n15\t-20\t100\n')
            overview=log_overview(logs,1);assert overview['count']==2
            selector=RoiDialog(overview);selector.canvas.draw()
            assert selector.roi is None and not selector.use.isEnabled()
            selector.close()
            app.processEvents();window.close()
            target.write_text(json.dumps({'status':'ok','version':__version__,'languages':labels,'checks':['GUI','workflow','CT slice','3D mesh','pulse figure','full-log ROI selector']},indent=2))
            return 0
        except BaseException:
            target.write_text(traceback.format_exc());return 1
    from app import QApplication,Window
    app=QApplication(sys.argv);window=Window();window.show()
    return app.exec()


if __name__=='__main__':
    sys.exit(main())
