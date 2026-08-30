# Medical segmentation export design

## Goal

Close the demo loop from interactive SAM2 masks to reproducible medical
volumes, patient-space meshes, and validation metrics.

## Architecture

- `medical3d/` contains the framework-independent core for mask IO, DICOM
  geometry, volume export, marching cubes, mesh export, metrics, checksums,
  and manifests.
- `medical_segmentation_pipeline.py` is the offline CLI. It accepts exported
  PNG masks plus an optional DICOM series and optional ground-truth masks.
- The SAM2 inference API caches every RLE result produced by prompts and video
  propagation. A Flask export endpoint reconstructs the selected object's
  volume and invokes the same core library as the CLI.
- The frontend exposes export only after full propagation and reports the
  generated files, mesh statistics, spatial status, and metric status.

## Data contract

The internal volume order is always `(z, y, x)` and mask values are binary
`uint8`. DICOM geometry records:

- row and column pixel spacing;
- median projected slice spacing;
- Image Orientation Patient row/column direction vectors;
- first sorted Image Position Patient as the origin;
- a voxel-to-patient affine in DICOM LPS coordinates.

The NIfTI export transposes `(z, y, x)` to `(x, y, z)` and converts the affine
from LPS to RAS. PLY and STL vertices remain in DICOM LPS millimetres and the
manifest identifies that coordinate system.

## Validation rules

- DICOM slices are sorted by projected Image Position Patient, with
  InstanceNumber only as a deterministic tie-breaker. Missing
  ImagePositionPatient is rejected because a patient-space origin cannot be
  reconstructed safely.
- DICOM rows, columns, and slice count must match the mask volume before its
  geometry can be attached.
- Ground truth must match the prediction shape. NIfTI ground truth must also
  match the exported affine within tolerance.
- Missing ground truth produces `ground_truth_missing`, never a fabricated
  score.
- Incomplete SAM2 propagation is rejected rather than filling uncached frames
  with empty masks.
- Existing non-empty mask output directories are rejected to prevent stale
  slices from escaping the manifest.
- Dice and IoU are reported globally and per slice; two empty masks score 1.

## Outputs

Each run writes:

- `masks/*.png`
- `mask_volume.npz`
- `mask_volume.nii.gz`
- `mesh.ply`
- `mesh.stl`
- `metrics.json`
- `manifest.json`

If DICOM geometry is unavailable, NPZ, masks, metrics, and a voxel-space mesh
are still produced with an explicit warning. NIfTI is written with identity
geometry and marked as voxel space.
