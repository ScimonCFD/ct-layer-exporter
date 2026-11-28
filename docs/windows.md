# Windows · Installation and distribution

[← Back to the README](../README.md)

## Install or use the portable edition

Open [Releases](https://github.com/ScimonCFD/ct-layer-exporter/releases/latest) and download the `*-Windows-x64-Setup.exe` installer. It installs for the current user without requiring administrator privileges. Python and its libraries are included; a separate Python environment is unnecessary.

The `*-Windows-x64-Portable.zip` edition contains the same application. Extract the entire ZIP, keep `_internal` alongside the executable and open `CTLayerExporter.exe`.

The binaries target 64-bit Windows 10/11. The installer is not digitally signed. CT scans, logs and personal paths are not bundled.

## Files and directories

| Content | Default location |
|---|---|
| Installed application | `%LOCALAPPDATA%\Programs\CT Layer Exporter` |
| Workspace and results | `%USERPROFILE%\CT Layer Exporter` |
| Preferred language | `%USERPROFILE%\CT Layer Exporter\ct_export\ui_preferences.json` |
| Volume cache | A `ct_layer_exporter_*` subdirectory within `%TEMP%` |
| Source CT and logs | The user-selected location; files are not moved |

Uninstallation removes the application and preserves user results. Override the workspace with `CT_EXPORT_WORKSPACE` and the cache directory with `CT_EXPORT_CACHE`. Working data is not written inside the installation directory.

## Verify a download

Each distribution includes `SHA256SUMS.txt`. In PowerShell:

```powershell
Get-FileHash .\CT-Layer-Exporter-1.0.0-Windows-x64-Setup.exe -Algorithm SHA256
```

Compare the value with the corresponding entry in `SHA256SUMS.txt`.

## Build using GitHub Actions

1. Open **Actions → Windows installer → Run workflow**.
2. Select the branch and start the workflow.
3. When it finishes, download the **CT-Layer-Exporter-Windows-x64** artefact.

Pushing a `v*` tag also starts the workflow. It uses a Windows runner, Python 3.11, PyInstaller and Inno Setup. Validation covers:

- The application test suite on Windows.
- Starting the packaged executable and switching between all three languages.
- Extracting a synthetic CT slice, constructing a 3D surface and generating a laser-point figure.
- Silent installation into a path containing spaces and running the installed application.
- Uninstallation.

Outputs comprise the installer, portable edition and checksums. Pushing a tag does not publish a release automatically: the artefact is attached to the workflow run.

## Build on a Windows computer

Install Python 3.11 x64 and [Inno Setup 6](https://jrsoftware.org/isinfo.php). From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r packaging\windows\requirements-build.txt
python -m unittest discover -s tests -p "test_*.py"
python -m PyInstaller --noconfirm --clean packaging\windows\ct-layer-exporter.spec
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" packaging\windows\installer.iss
```

The portable application is created in `dist\CTLayerExporter\`. The installer is created in `dist\installer\`.

To check the executable without loading personal data:

```powershell
$report = Join-Path $env:TEMP 'ct-smoke.json'
Start-Process .\dist\CTLayerExporter\CTLayerExporter.exe -ArgumentList @('--smoke-test', ('"' + $report + '"')) -Wait
Get-Content $report
```

The report should contain `"status": "ok"`. This check uses synthetic data and does not export a personal scan.

## Publish a validated build

Prepare a draft release with the tag `v<version>` and run **Publish tested Windows installer**, supplying the successful build's run ID. This second workflow downloads the artefact, verifies its checksums, attaches the three files and publishes the release.

## Packaging references

- [PyInstaller: specification files and bundled resources](https://pyinstaller.org/en/stable/spec-files.html).
- [Inno Setup: per-user installation with `PrivilegesRequired=lowest`](https://jrsoftware.org/is6help/topic_setup_privilegesrequired.htm).
