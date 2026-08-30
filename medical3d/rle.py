from __future__ import annotations

from typing import Dict, Mapping, Optional, Tuple

import numpy as np
from pycocotools.mask import decode


class RLEMaskVolumeStore:
    def __init__(self, num_frames: int) -> None:
        if num_frames <= 0:
            raise ValueError("num_frames must be positive")
        self.num_frames = int(num_frames)
        self._masks: Dict[int, Dict[int, Dict[str, object]]] = {}
        self._shape: Optional[Tuple[int, int]] = None

    @property
    def object_ids(self) -> Tuple[int, ...]:
        return tuple(sorted(self._masks))

    def record(
        self,
        frame_index: int,
        object_id: int,
        rle: Mapping[str, object],
    ) -> None:
        if not 0 <= frame_index < self.num_frames:
            raise ValueError(
                f"frame_index {frame_index} is outside [0, {self.num_frames})"
            )
        size = tuple(int(value) for value in rle["size"])
        if len(size) != 2:
            raise ValueError(f"RLE size must have two values, got {size}")
        if self._shape is None:
            self._shape = size
        elif self._shape != size:
            raise ValueError(f"RLE shape {size} does not match {self._shape}")
        counts = rle["counts"]
        if isinstance(counts, bytes):
            counts = counts.decode("ascii")
        self._masks.setdefault(int(object_id), {})[int(frame_index)] = {
            "size": list(size),
            "counts": str(counts),
        }

    def remove_object(self, object_id: int) -> None:
        self._masks.pop(int(object_id), None)

    def clear(self) -> None:
        self._masks.clear()
        self._shape = None

    def coverage(self, object_id: int) -> Dict[str, int]:
        frames = self._masks.get(int(object_id), {})
        return {
            "cached_frames": len(frames),
            "total_frames": self.num_frames,
        }

    def volume_for_object(
        self,
        object_id: int,
        *,
        require_complete: bool = False,
    ) -> np.ndarray:
        frames = self._masks.get(int(object_id))
        if not frames or self._shape is None:
            raise ValueError(f"No masks cached for object {object_id}")
        if require_complete and len(frames) != self.num_frames:
            raise ValueError(
                f"Mask propagation is incomplete for object {object_id}: "
                f"{len(frames)}/{self.num_frames} frames cached"
            )
        volume = np.zeros((self.num_frames, *self._shape), dtype=np.uint8)
        for frame_index, rle in frames.items():
            decoded = decode(rle)
            if decoded.ndim == 3:
                decoded = decoded[:, :, 0]
            volume[frame_index] = decoded.astype(bool).astype(np.uint8)
        return volume
