# Worked example · Layer 158

[← Back to the README](../../README.md)

![Laser positions from the original log and the existing exported CT slice](../images/layer-0158-comparison.png)

## Source of this example

This figure was prepared from the completed user export `capas_20261128_000304_444835`, produced by CT Layer Exporter. Its saved configuration and `correspondencias.csv` were used to identify the image and its Z position. The CT panel uses **`PNG/capa_0158.png` from that export**, not a newly sampled slice or a substitute screenshot.

The original `Packet data for layer 158, laser 4.txt` was read directly. Log positions were retained when recorded `Demand laser power (mean)` was greater than zero and `Demand X/Y` lay inside the specimen ROI saved as `pulse_roi`. This is the same filtering used by the third panel. No existing overlay figure or extracted NPZ cache was used to construct this example.

## Saved calibration

| Parameter | Value |
|---|---|
| First identified reference | Layer 101 at Z 0.35 mm |
| Second identified reference | Layer 766 at Z 20.10 mm |
| Total requested layers | 766 |
| Fitted spacing | 0.029699248120300753 mm per layer |
| Layer 158 Z | 2.0428571428571427 mm |
| Log ROI | X [−42.2, −26.7], Y [39, 46] mm |
| Laser-on positions within the ROI | 15,436 |
| CT pixel spacing | 0.015913 mm |
| Export display window | Black 2,700; white 8,000 |
| Saved X/Y transformation | No translation or rotation |

Layer 158 was not one of the two calibration references. Its position follows the user's regular-spacing mapping:

```text
Z(158) = 0.35 + (158 − 101) × (20.10 − 0.35) / (766 − 101)
       = 2.0428571428571427 mm
```

## Reading the comparison

- **Left:** demanded laser positions in machine coordinates. The dashed rectangle marks the saved specimen ROI.
- **Right:** the existing 8-bit CT export, shown with its original display contrast and pixel values in CT scene coordinates.
- Both panels use the same scale in millimetres and are independently centred for display. Axis origins remain explicit.
- No image resampling, additional contrast mapping, mirroring, X/Y registration or fitted overlay is applied by the figure script.

The shapes and dimensions can be inspected side by side. The figure does **not** establish a registered geometric match, manufacturing accuracy or independently verified physical layer identity. CT scene coordinates and machine coordinates remain separate.

## Refining the correspondence

This is an initial, approximate calibration, and the layer 158 example still shows visible differences. A saved layer number identifies the position predicted by the user's references; it does not confirm that the physical CT slice has been identified correctly.

To refine the mapping:

1. Return to step 3 and inspect each reference using a distinctive feature. Adjust its CT Z position and save the correct log layer number.
2. Prefer references separated in height, with features that can be recognised reliably. Apply the numbering again after updating both references.
3. Check several additional layers across the build height, including layers that were not used for calibration. Re-export after reviewing the revised mapping.

Refining the references changes the fitted Z offset and spacing and may improve correspondence. It does not automatically correct X/Y alignment or dimensional differences. If discrepancies remain, check that the CT and ROI represent the same specimen, then review orientation, X/Y registration and CT voxel spacing. The log records demanded laser positions, whereas the CT observes the manufactured material; their outlines need not be identical.

The published figure preserves the original export and calibration so that these differences remain visible. It has not been adjusted to imply a closer match.

## Provenance without personal paths

[The accompanying JSON](../images/layer-0158-comparison.json) records the layer, Z, references, ROI, point count, image dimensions and SHA-256 digests of the original CT PNG, log and export configuration. Personal source paths are omitted. Raw logs, TIFFs, the full CT volume and the user's complete configuration are not published with this example.

## Reproduce with your local files

From the repository root, after installing `requirements.txt`:

```bash
python tools/create_layer_comparison.py \
  --export /path/to/capas_20261128_000304_444835 \
  --logs /path/to/original/logs \
  --layer 158 \
  --output docs/images/layer-0158-comparison.png
```

In Windows PowerShell, use the same arguments on a single line:

```powershell
python tools/create_layer_comparison.py --export "C:\Exports\capas_20261128_000304_444835" --logs "C:\Build logs" --layer 158 --output docs/images/layer-0158-comparison.png
```

The script checks that the CSV Z agrees with the saved calibration, uses the saved specimen ROI and writes a PNG plus path-free JSON metadata. It expects an unregistered export in CT scene coordinates and rejects a saved non-zero X/Y transformation. It reads the existing export and source log without modifying them. Generating this figure does not require loading the full CT volume.
