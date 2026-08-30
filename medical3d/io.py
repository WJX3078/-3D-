from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class LoadedVolume:
    volume: np.ndarray
    source_files: Tuple[Path, ...]
    affine_ras: Optional[np.ndarray] = None


def _natural_key(path: Path) -> Tuple[object, ...]:
    return tuple(
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", path.name)
    )


def load_mask_series(
    mask_dir: Path,
    *,
    pattern: str = "out_*.png",
    threshold: int = 0,
) -> Tuple[np.ndarray, List[Path]]:
    mask_dir = Path(mask_dir)
    mask_files = sorted(mask_dir.glob(pattern), key=_natural_key)
    if not mask_files:
        raise ValueError(f"No mask files matching {pattern!r} found in {mask_dir}")

    slices = []
    expected_shape = None
    for mask_file in mask_files:
        mask = np.asarray(Image.open(mask_file).convert("L")) > threshold
        if expected_shape is None:
            expected_shape = mask.shape
        elif mask.shape != expected_shape:
            raise ValueError(
                f"Mask {mask_file.name} has shape {mask.shape}; expected {expected_shape}"
            )
        slices.append(mask.astype(np.uint8))
    return np.stack(slices, axis=0), mask_files


def load_volume_source(
    source: Path,
    *,
    pattern: str = "out_*.png",
    threshold: int = 0,
) -> LoadedVolume:
    source = Path(source)
    if source.is_dir():
        volume, files = load_mask_series(source, pattern=pattern, threshold=threshold)
        return LoadedVolume(volume=volume, source_files=tuple(files))

    lower_name = source.name.lower()
    if lower_name.endswith(".nii") or lower_name.endswith(".nii.gz"):
        try:
            import nibabel as nib
        except ImportError as exc:
            raise RuntimeError("nibabel is required to read NIfTI volumes") from exc
        image = nib.load(str(source))
        volume_xyz = np.asanyarray(image.dataobj)
        if volume_xyz.ndim != 3:
            raise ValueError(f"Expected a 3D NIfTI volume, got {volume_xyz.shape}")
        volume_zyx = np.transpose(volume_xyz, (2, 1, 0))
        return LoadedVolume(
            volume=(volume_zyx > threshold).astype(np.uint8),
            source_files=(source,),
            affine_ras=np.asarray(image.affine, dtype=float),
        )

    if lower_name.endswith(".npz"):
        with np.load(source) as data:
            for key in ("volume", "mask", "prediction"):
                if key in data:
                    volume = np.asarray(data[key])
                    break
            else:
                raise ValueError(
                    f"NPZ {source} must contain one of: volume, mask, prediction"
                )
            affine_ras = (
                np.asarray(data["affine_ras"], dtype=float)
                if "affine_ras" in data
                else None
            )
        if volume.ndim != 3:
            raise ValueError(f"Expected a 3D NPZ volume, got {volume.shape}")
        return LoadedVolume(
            volume=(volume > threshold).astype(np.uint8),
            source_files=(source,),
            affine_ras=affine_ras,
        )

    if lower_name.endswith(".npy"):
        volume = np.load(source)
        if volume.ndim != 3:
            raise ValueError(f"Expected a 3D NPY volume, got {volume.shape}")
        return LoadedVolume(
            volume=(volume > threshold).astype(np.uint8),
            source_files=(source,),
        )

    raise ValueError(f"Unsupported volume source: {source}")


def write_mask_series(
    volume: np.ndarray,
    output_dir: Path,
    *,
    names: Optional[Sequence[str]] = None,
) -> List[Path]:
    volume = (np.asarray(volume) > 0).astype(np.uint8)
    if volume.ndim != 3:
        raise ValueError(f"Expected a 3D volume, got {volume.shape}")
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    paths = []
    for frame_index, mask in enumerate(volume):
        name = names[frame_index] if names is not None else f"mask_{frame_index:05d}.png"
        path = output_dir / name
        Image.fromarray(mask * 255).save(path)
        paths.append(path)
    return paths
