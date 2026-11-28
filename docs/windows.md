# Windows · Instalación y distribución

[← Volver al README](../README.md)

## Instalar o usar la edición portátil

Abre [Releases](https://github.com/ScimonCFD/ct-layer-exporter/releases/latest) y descarga el instalador `*-Windows-x64-Setup.exe`. Instala para el usuario actual, sin requerir permisos de administrador. Incluye Python y sus bibliotecas; no hace falta preparar un entorno Python.

La edición `*-Windows-x64-Portable.zip` contiene la misma aplicación. Descomprime todo el ZIP, conserva la carpeta `_internal` junto al ejecutable y abre `CTLayerExporter.exe`.

Los binarios son para Windows 10/11 de 64 bits. El instalador no tiene firma digital. No contiene CT, logs ni rutas personales.

## Archivos y carpetas

| Contenido | Ubicación predeterminada |
|---|---|
| Aplicación instalada | `%LOCALAPPDATA%\Programs\CT Layer Exporter` |
| Área de trabajo y resultados | `%USERPROFILE%\CT Layer Exporter` |
| Idioma preferido | `%USERPROFILE%\CT Layer Exporter\ct_export\ui_preferences.json` |
| Caché del volumen | Subcarpeta `ct_layer_exporter_*` en `%TEMP%` |
| Fuentes CT y logs | La ubicación elegida por el usuario; no se mueven |

La desinstalación elimina el programa; los resultados del usuario se conservan. Puedes cambiar el área de trabajo con `CT_EXPORT_WORKSPACE` y la caché con `CT_EXPORT_CACHE`. La aplicación no escribe datos de trabajo dentro de su directorio de instalación.

## Verificar una descarga

Cada distribución incluye `SHA256SUMS.txt`. En PowerShell:

```powershell
Get-FileHash .\CT-Layer-Exporter-1.0.0-Windows-x64-Setup.exe -Algorithm SHA256
```

Compara el valor con la línea correspondiente en `SHA256SUMS.txt`.

## Compilar en GitHub Actions

1. Abre **Actions → Windows installer → Run workflow**.
2. Selecciona la rama y ejecuta el flujo.
3. Al terminar, descarga el artefacto **CT-Layer-Exporter-Windows-x64**.

También se ejecuta al subir una etiqueta `v*`. El flujo usa un equipo Windows, Python 3.11, PyInstaller e Inno Setup. Las pruebas comprueban:

- La suite de la aplicación en Windows.
- La apertura del ejecutable empaquetado y los tres idiomas.
- La extracción de un corte sintético, la superficie 3D y una figura de puntos.
- La instalación silenciosa en una ruta con espacios y la ejecución del programa instalado.
- La desinstalación.

Los resultados son el instalador, la edición portátil y sus checksums. Subir una etiqueta no publica automáticamente una Release: el artefacto se adjunta a la ejecución del flujo.

## Compilar en un equipo Windows

Necesitas Python 3.11 x64 e [Inno Setup 6](https://jrsoftware.org/isinfo.php). Desde la raíz del repositorio:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r packaging\windows\requirements-build.txt
python -m unittest discover -s tests -p "test_*.py"
python -m PyInstaller --noconfirm --clean packaging\windows\ct-layer-exporter.spec
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" packaging\windows\installer.iss
```

El ejecutable portátil queda en `dist\CTLayerExporter\`. El instalador queda en `dist\installer\`.

Para comprobar el ejecutable sin cargar datos personales:

```powershell
$report = Join-Path $env:TEMP 'ct-smoke.json'
Start-Process .\dist\CTLayerExporter\CTLayerExporter.exe -ArgumentList @('--smoke-test', ('"' + $report + '"')) -Wait
Get-Content $report
```

El informe debe contener `"status": "ok"`. Se usan datos sintéticos y no se exporta ningún escaneo personal.

## Referencias del empaquetado

- [PyInstaller: archivos de especificación y recursos incluidos](https://pyinstaller.org/en/stable/spec-files.html).
- [Inno Setup: instalación por usuario con `PrivilegesRequired=lowest`](https://jrsoftware.org/is6help/topic_setup_privilegesrequired.htm).

Para publicar los archivos de una ejecución ya validada, prepara una Release en borrador con etiqueta `v<version>` y ejecuta **Publish tested Windows installer** indicando el ID de la ejecución de construcción. Este segundo flujo descarga el artefacto, verifica sus checksums, adjunta los tres archivos a la Release y la publica.
