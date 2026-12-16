# CT Layer Exporter · User manual

[← Back to the README](../README.md)

## Getting started

On Windows, install the application from [Releases](https://github.com/ScimonCFD/ct-layer-exporter/releases/latest), or extract the entire portable ZIP and open `CTLayerExporter.exe`. Python and VGSTUDIO MAX are not required separately.

To run from source, create and activate a Python 3.11 environment, install `requirements.txt` and run `python app.py`. A graphical desktop session is required.

The application starts without a preloaded specimen. Select **English** in the top-right **Idioma / Language / Lingua** selector. English, Spanish and Italian can be selected at any time without resetting Z or calibration. The preference is saved independently of the specimen configuration.

## The five-step workflow

Use **Previous / Next** or click a step directly. Navigation preserves the loaded object, selected Z and calibration. All three viewers remain together; progress and **Cancel** remain visible during operations.

### 1 · Load CT

Open a `.vgl` project and select a compatible full volume. Keep the accompanying `[vg-data]` directory beside the project. Reading the project automatically builds a reduced 3D surface and calculates its X/Y bounds.

The bounds describe the entire transformed voxel volume, including possible air margins, rather than segmented material. Without a loaded CT-to-machine transformation, slices use CT scene coordinates.

The initial 3D surface threshold and display contrast are estimated separately for each loaded volume, because CT intensity scales vary between scans. Loading a saved configuration preserves its contrast. These automatic estimates are starting points: check the visible geometry and adjust them if required. Large volumes take longer to decompress on their first load; subsequent loads reuse the local cache.

The initial viewing plane is at the centre of the CT extent. This is a browsing position, not an assignment to layer 1, and does not change calibration or export positions. At Min Z or Max Z, an oblique volume may intersect the plane only at a corner, so no sampled CT data may be visible. Selecting a layer in step 4 moves the plane to that layer's calculated position.

Drag anywhere in the 3D viewer to rotate, including its margins. Scroll the mouse wheel to zoom. Adjust **3D surface threshold** and click **Update 3D viewer** to rebuild the preview if required. The threshold changes the surface preview, not the extracted slices.

### 2 · Logs and specimen

**ROI** stands for **Region of Interest**. In this tool it is the rectangle enclosing the specimen’s laser points within the full machine log. Its four bounds are minimum X, maximum X, minimum Y and maximum Y in millimetres, in machine coordinates. Only points within this rectangle are included; it does not crop the CT volume or establish layer correspondence.

Enter the total number of layers and select the log directory. The specimen ROI starts unconfirmed, with no preset region. Choose a recognisable **Log layer** in the third panel and click **Select ROI in the full log view…**. Draw a rectangle around the specimen, then click **Use this region for the specimen**. The overview samples up to 80,000 laser-on positions for display, while scanning all records for the full extent. Subsequent point figures and exports filter every source record.

If coordinates are known, enter the four bounds and click **Confirm ROI for this object**. Confirmation records a visual user selection, not an automatically validated match. Similar specimens may require the build layout or specimen records to distinguish them. CT coordinates cannot determine which machine region was scanned.

The four log ROI fields filter machine coordinates; they do not change the automatically calculated CT bounds. The ROI and its object/log-folder binding are saved with the configuration. Pulses and comparisons remain unavailable until confirmation. Changing the object, project path, log folder or ROI bounds invalidates the confirmation; old configurations without the binding require confirmation again.

The third panel displays demanded coordinates from the selected log layer, filtered to the ROI and recorded power greater than zero. Changing **Log layer** preserves CT Z and updates **This slice corresponds to layer**. This does not save a reference or change the calibration.

**Generate figures for all layers** processes layers 1 to N after the specimen ROI has been confirmed for the loaded object. It uses the output directory selected in step 5 and creates `pulsos_<timestamp>/` containing:

- `layer_XXXX_roi_points.png`: a figure with consistent limits and scale.
- A JSON file per figure containing layer number, ROI, point count and source.
- `layers.csv`: an index with `ok`, `empty_roi` or `missing_log` statuses.
- `settings.json`: generation settings.

Progress is shown during generation. **Cancel** preserves completed figures and the partial index. **Open last export**, in step 5, opens the result.

Previously extracted NPZ coordinates can be reused for the original logs when the cached region covers the requested ROI. Otherwise, the TSV logs are read directly. Large log files can take time to process. Newly generated figures are cached for subsequent browsing during the session.

Here, ‘pulses’ means log samples of `Demand X/Y` with `Demand laser power (mean) > 0`. These positions do not establish the physical pulse count or measure consolidated material.

### 3 · References

1. Choose a recognisable layer in the log panel, for example a layer containing a distinctive mark.
2. Browse CT Z until the displayed slice appears to correspond to that layer.
3. Enter the actual log layer number under **This slice corresponds to layer** and click **Save reference 1**.
4. Find another recognisable slice, assign its layer number and click **Save reference 2**.
5. Click **Apply layer numbering**.

**Reference 1 and Reference 2 are reference slots, not layer numbers.** Their actual layer numbers and Z positions are displayed explicitly.

A reference is saved against the CT image currently displayed. Assigning a reference is prevented while another slice is loading. Identical layer numbers or identical Z positions are rejected.

The fitted mapping is:

```text
spacing = (Z_B − Z_A) / (layer_B − layer_A)
Z(layer) = Z_A + (layer − layer_A) × spacing
```

This determines the offset, build direction and regular spacing in Z. Layers outside the two references are extrapolated. The mapping does not register X/Y or prove physical identity.

Applying references selects **Use two identified slices** as the export spacing mode. The expected layer height remains unchanged. The interface compares fitted and expected spacing and reports whether the requested range extends beyond the CT.

**Clear layer calibration** returns to geometric spacing across the CT extent. Changing the loaded object clears its calibration. **Save configuration** preserves both references.

### 4 · Check

Select a third **Layer to check**, distinct from both references. The application moves the CT plane to that layer's calculated Z and selects the same log layer in the third panel. Compare their shapes visually. If needed, return to step 3 and refine the references.

**Preview** generates a side-by-side CT/laser-point comparison using the confirmed machine ROI, with equal millimetre scales and separate coordinate origins. It does not generate an overlay or confirm a physical match automatically.

### 5 · Export

Review the numbering summary and the saved reference layer numbers and positions. Choose an output directory and click **Export layers**. Each operation creates a new directory containing:

```text
capas_<timestamp>/
├── PNG/
├── TIFF16/
├── comparaciones/           Optional
├── configuracion.json
├── correspondencias.csv
└── estado.json
```

These names are retained for compatibility with existing exports.

PNG files use the selected display contrast. TIFFs contain resampled 16-bit intensities. Original voxel data and linear interpolation are used for extraction; only the 3D preview is reduced.

Layers 1 to N are processed. A plane completely outside the CT is recorded as `OUTSIDE_CT_VOLUME` without an image. Layer numbers are preserved. A missing log does not prevent CT export; its absence is recorded. Comparison figures require a confirmed ROI and are generated only when requested and a log is available. Disable comparison output to export CT slices without a log ROI.

Progress advances after each layer is processed, including skipped out-of-volume planes. Loading the volume initially uses an activity indicator. Cancelling preserves partial outputs and their recorded status; source files are not modified.

## Choosing Z directly

Use **Enter plane Z (mm)** and press Enter or **Go to Z**, move the slider, or select **Min Z / Max Z**. The yellow plane in the first panel and the CT slice in the second panel use the same Z.

The minimum and maximum positions are based on voxel-centre bounds, not automatic detection of the first or last manufactured material. CT volumes may include air, supports or cropped regions.

## Alternative layer-spacing modes

In addition to calibration using two references, step 3 provides:

| Mode | Behaviour |
|---|---|
| **Use calculated: extent / (N − 1)** | Distributes layer centres between the CT endpoints. |
| **Use expected layer height** | Uses the supplied expected spacing and selected build direction. |
| **Use two identified slices** | Fits Z positions to the two saved references. |

For geometric modes without references:

```text
Z(layer) = Z_start_CT + direction × (layer − 1) × chosen_spacing
```

Here, layer 1 is placed at the first CT voxel-centre plane, or the last if direction is negative. This is a geometric assumption, not detection of physical layer 1. With reference calibration, layer 1 can lie outside the CT.

The interface shows CT Z extent, total layer count, calculated height, expected height and effective export spacing. Warnings report differences between calculated and expected spacing. The expected value is never silently replaced. These settings and the references are saved in export metadata.

## Supported formats and limitations

- **CT:** VGL containing a full UInt16 volume stored as a gzip sequence, one complete XY slice per file, uniform spacing and a scene transformation.
- **Logs:** TSV files named `Packet data for layer N, laser 4.txt`, with `Demand X`, `Demand Y` and `Demand laser power (mean)` columns.
- **Analysis masks:** masked objects are excluded because the reader does not interpret their masks. It does not silently replace them with a full volume.
- **Other geometries:** STL, all CT encodings, oblique native grids and VGSTUDIO rendering or measurement annotations are not supported.
- **Byte order:** configurable; it may not be specified in the original project.

The CT-to-machine X/Y transformation can be supplied through a saved configuration. Full CT bounds are recalculated after applying it. Comparison figures keep the two panels separate and do not generate an overlay. Z calibration alone does not establish that a loaded CT is the specimen represented by the chosen ROI.

## Local configuration

**Save configuration** produces JSON containing source paths, layer count, ROI, chosen spacing, references and the X/Y transformation. **Load configuration** restores these settings. Older configurations are migrated to the 1-to-N export range; obsolete manual first/last-layer fields are not reused.

Configuration files contain local paths and should remain outside the shared repository.

| Environment variable | Purpose |
|---|---|
| `CT_EXPORT_WORKSPACE` | Initial working directory. |
| `CT_EXPORT_PROJECT` | Optional project path placed in the input field at startup. |
| `CT_EXPORT_PRESET` | Optional local JSON loaded at startup. |
| `CT_EXPORT_CACHE` | Volume-cache directory; defaults to a user-specific temporary directory. |
| `CT_EXPORT_NATIVE_CACHE` | Optional existing NPY cache. |
| `CT_EXPORT_CACHE_MANIFEST` | Metadata checked before reusing a cache: project, grid, spacing and source files. |
| `CT_EXPORT_UI_PREFERENCES` | Location of the language-preference JSON. |
| `CT_EXPORT_UI_LANGUAGE` | Startup language override: `en`, `es` or `it`. |

The configuration can also specify `reference_figures` for existing `layer_NNNN_roi_points.png` images and `extracted` for previously extracted NPZ coordinates. Otherwise, logs are read directly. Caches and specimen data are not included in the distribution.

For the installed Windows edition, the workspace defaults to `%USERPROFILE%\CT Layer Exporter`. See [the Windows guide](windows.md) for installation, cache and preference locations. When running from source, the working directory is used unless overridden.

## Development checks

```bash
python -m unittest discover -s tests -p 'test_*.py'
```

The suite covers analytic-field interpolation, rotations and translations, forward and reverse calibration, out-of-volume planes, cancellation, missing logs, output protection, specimen filtering, 3D interaction, workflow navigation and language switching. For headless interface checks, use `QT_QPA_PLATFORM=offscreen`. Normal interactive use requires a graphical desktop.
