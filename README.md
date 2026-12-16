<p align="center">
  <img src="docs/images/banner.svg" alt="CT Layer Exporter — from CT volumes to build layers" width="100%">
</p>

<p align="center">
  <strong>From CT volumes to manufacturing layers, with a visual comparison at every step.</strong><br>
  3D visualisation · CT slices · LPBF laser points · Two-reference calibration
</p>

<p align="center">
  <a href="https://github.com/ScimonCFD/ct-layer-exporter/actions/workflows/windows.yml"><img alt="Windows x64" src="https://img.shields.io/badge/Windows-x64-0078D4"></a>
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&amp;logoColor=white">
  <img alt="Desktop GUI" src="https://img.shields.io/badge/Desktop-PySide6-41CD52">
  <img alt="Languages" src="https://img.shields.io/badge/Languages-EN%20%C2%B7%20ES%20%C2%B7%20IT-168c94">
</p>

<p align="center">
  <a href="https://github.com/ScimonCFD/ct-layer-exporter/releases/latest"><strong>Download for Windows</strong></a>
  &nbsp;·&nbsp; <a href="#five-steps-from-start-to-finish">Getting started</a>
  &nbsp;·&nbsp; <a href="docs/manual.md">User manual</a>
  &nbsp;·&nbsp; <a href="docs/windows.md">Installation and building</a>
</p>

---

**CT Layer Exporter** helps you explore a scanned specimen, identify which Z position corresponds to each printed layer and export the resulting CT slices. Laser positions recorded in LPBF machine logs provide a visual reference for comparing the build geometry with the scan.

Three views remain visible together: **the 3D object**, **the CT slice at the selected plane** and **the laser points from a chosen log layer**. Two recognisable slices define the layer numbering; a third layer provides a separate visual check.

![Three simultaneous views and a layer comparison using real data](docs/images/workflow-check.png)

<sub>Application running on Linux with a real specimen. The Windows workflow is the same. Personal paths have been replaced with example paths; physical correspondence is checked visually by the user.</sub>

## Example from a completed export

The comparison below uses **layer 158 from an actual user export**, with the user's saved two-reference calibration. The CT panel displays the existing exported PNG; the laser positions were reconstructed directly from that layer's original machine log using the saved specimen ROI.

![Layer 158: original machine-log laser positions compared with the CT PNG exported by this tool](docs/images/layer-0158-comparison.png)

> **Reference selection affects the result.** This example shows an initial, approximate calibration; layer 158 still differs visibly from the log geometry. The calculated slice positions depend on how accurately the user identifies the two reference layers in the CT. Refine their Z positions in step 3, apply the numbering again and check several other layers before re-exporting. This may improve layer correspondence, but does not guarantee identical outlines: specimen selection, the log ROI, X/Y registration and CT dimensional calibration may also need checking. Recorded laser positions and the scanned manufactured surface are different observations.

| Saved analysis parameter | Value |
|---|---|
| Calibration references | Layer **101 → Z 0.35 mm**; layer **766 → Z 20.10 mm** |
| Example layer | **158**, distinct from both references |
| Calculated CT position | **Z = 2.042857 mm** |
| Regular layer spacing | **29.699 µm** |
| Specimen ROI in machine coordinates | X **−42.2 to −26.7 mm**; Y **39 to 46 mm** |
| Laser-on log positions within the ROI | **15,436** |

Both panels use the same display scale in millimetres, with their own coordinate origins. **No X/Y registration, mirroring or overlay has been applied**, and the CT pixels and contrast have not been altered. This is a visual comparison, not an automatically validated physical match.

[Example provenance and reproduction instructions](docs/examples/layer-0158.md) · [Figure metadata and source checksums](docs/images/layer-0158-comparison.json)

## Five steps, from start to finish

| Step | What you do | What you get |
|:--:|---|---|
| **1 · Load CT** | Open the `.vgl` project and select the specimen volume. | An interactive 3D object and its physical dimensions. |
| **2 · Logs and specimen** | Choose the logs, total layer count and specimen region in machine coordinates. | Layer-by-layer laser points filtered to that specimen. |
| **3 · References** | Find two recognisable CT slices, assign their log layer numbers and apply the numbering. | The Z offset, build direction and regular layer spacing. |
| **4 · Check** | Select another layer and compare its calculated CT slice with its log points. | A visual check using a layer outside the two calibration references. |
| **5 · Export** | Review the references, choose the destination and export. | PNG images, 16-bit TIFFs, a layer-to-Z table and metadata. |

Use **Previous / Next** or select a step directly. Going back preserves the calibration. Progress and **Cancel** remain visible throughout.

<details>
<summary><strong>View the logs, references and export screens</strong></summary>

### Select the specimen region in the logs

![Specimen region and batch laser-point figures](docs/images/workflow-logs.png)

### Identify two reference slices

![Layer calibration using two recognisable slices](docs/images/workflow-references.png)

### Review and export

![Reference summary and export settings](docs/images/workflow-export.png)

</details>

## Install on Windows

**64-bit Windows 10/11. No separate Python or VGSTUDIO MAX installation is required.**

1. Open the [latest release](https://github.com/ScimonCFD/ct-layer-exporter/releases/latest).
2. Download `CT-Layer-Exporter-1.1.0-Windows-x64-Setup.exe`.
3. Run the installer and open **CT Layer Exporter** from the Start menu.

Installation is per user, with an optional desktop shortcut. A **Portable.zip** edition is also available: extract the entire archive and open `CTLayerExporter.exe`.

The application starts without a preloaded CT. Users supply their own files; scans, logs and specimen configurations are not bundled. The installed edition saves results to `%USERPROFILE%\CT Layer Exporter\ct_export` by default. Choose another destination in step 5 if required.

See the [Windows guide](docs/windows.md) for build instructions, checksum verification and file locations.

## What you can do

- **Explore in 3D:** drag anywhere in the viewer to rotate; use the mouse wheel to zoom.
- **Choose a slice:** enter Z in millimetres, move the slider or click **Min Z / Max Z**. The plane and CT slice update together.
- **Compare with the build:** change the log layer without moving CT Z while finding references. In step 4, the layer selector updates both the calculated CT slice and the log.
- **Generate all laser-point figures:** export one PNG per layer at a consistent scale, together with a CSV index and source metadata.
- **Adjust the display:** change the visible contrast without changing the sampled intensities in exported TIFFs.
- **Resume your work:** save and load the specimen configuration.
- **Switch language:** English, Spanish or Italian, without losing Z or references. The application remembers the preference. Select **English** in the top-right language selector when first opening the application.

## How layers are positioned

If layer `A` is identified at `Z_A` and layer `B` at `Z_B`, the application calculates:

```text
spacing = (Z_B − Z_A) / (B − A)
Z(layer) = Z_A + (layer − A) × spacing
```

**‘Reference 1’ means the first saved reference, not layer 1.** Enter the actual layer number under **‘This slice corresponds to layer’**.

For example, identifying layer **101 at 0.35 mm** and layer **766 at 20.10 mm** gives a spacing of approximately **29.699 µm**. Earlier and later positions are extrapolated using the same spacing. A layer outside the CT is recorded in the CSV without an image; the remaining layers are not renumbered.

You can also distribute layers across the CT extent or use an expected layer height. These modes apply a geometric assumption; they do not identify physical layers automatically.

## Input files

| Source | Supported format |
|---|---|
| **CT** | VGL project containing a full UInt16 volume, complete XY gzip slices, uniform spacing and a scene transformation. Keep its `[vg-data]` directory alongside the project. |
| **Logs** | TSV files named `Packet data for layer N, laser 4.txt`, with `Demand X`, `Demand Y` and `Demand laser power (mean)` columns. |
| **Configuration** | JSON saved by the application, including paths, the ROI and references. |

This is **not a universal VGL importer**: analysis masks, oblique native grids and other volume encodings are not supported. Incompatible objects are skipped with an explanation. See [supported formats and limitations](docs/manual.md#supported-formats-and-limitations).

### Select the specimen ROI

**ROI** stands for **Region of Interest**. In this tool it is the rectangle enclosing the specimen’s laser points within the full machine log. Its four bounds are minimum X, maximum X, minimum Y and maximum Y in millimetres, in machine coordinates. Only points within this rectangle are included; it does not crop the CT volume or establish layer correspondence.

The third panel filters points using a rectangular region in **machine coordinates**, independently of the CT coordinate system. **There is no automatically selected specimen ROI.** In step 2, choose a recognisable **Log layer**, open **Select ROI in the full log view…**, draw a rectangle around the specimen and choose **Use this region for the specimen**. Alternatively, enter the four bounds and click **Confirm ROI for this object**. The full view displays a bounded representative sample; subsequent figures and exports filter the complete source records.

Pulses and CT/log comparisons remain unavailable until the ROI is confirmed. Changing the object, project path, log folder or ROI bounds invalidates the confirmation. A saved configuration restores it only for the same object and log folder. Older configurations require confirmation. **Similar-looking specimens can remain ambiguous:** use the build layout or specimen records to identify the correct region; the tool does not infer physical identity from the scan. CT-only export remains available without a log ROI.

Here, ‘pulses’ refers to demanded laser positions with recorded power greater than zero. These are log samples, not measurements of consolidated material. Z calibration does not register X/Y automatically. Comparison figures show CT and log points in separate panels at the same millimetre scale; no overlay is generated.

## Exported files

```text
capas_<timestamp>/
├── PNG/                     Display slices using the selected contrast
├── TIFF16/                  Resampled 16-bit intensities
├── comparaciones/           CT and selected-ROI points in separate panels
├── configuracion.json       Sources, geometry and references
├── correspondencias.csv     Layer number → Z, output paths and status
└── estado.json              Complete, cancelled or failed export status
```

These output names are retained for compatibility with existing exports. Laser-point generation creates a `pulsos_<timestamp>/` directory containing figures, per-layer JSON metadata, `layers.csv` and `settings.json`. Missing logs and regions with no laser points have distinct statuses. Cancelling preserves completed outputs.

## Run from source

**64-bit Python 3.11** and a graphical desktop session are recommended.

```bash
git clone https://github.com/ScimonCFD/ct-layer-exporter.git
cd ct-layer-exporter
python -m venv .venv
```

Activate the environment:

```bash
# Linux / macOS
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

Then:

```bash
python -m pip install -r requirements.txt
python app.py
```

The Windows installer uses `launcher.py` to prepare writable user directories. During development, open `app.py` directly. See [local configuration](docs/manual.md#local-configuration) for workspace and cache options.

## Development and tests

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

Tests cover CT resampling, calibration, coordinate transformations, log filtering, partial exports, workflow navigation and language switching. The [GitHub Actions workflow](https://github.com/ScimonCFD/ct-layer-exporter/actions/workflows/windows.yml) runs the tests on Windows, packages the application and checks both the portable executable and installation and uninstallation.

**Windows builds:** [packaging guide](docs/windows.md) · **Detailed usage:** [user manual](docs/manual.md)
