import tempfile
import sys
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import mask_reconstruction


class MaskReconstructionTests(unittest.TestCase):
    def test_single_voxel_volume_builds_closed_cube_mesh(self):
        volume = np.ones((1, 1, 1), dtype=bool)

        vertices, faces = mask_reconstruction.volume_to_surface_mesh(volume)

        self.assertEqual(len(vertices), 8)
        self.assertEqual(len(faces), 12)

    def test_mask_series_can_be_loaded_and_written_as_point_cloud(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            mask = np.zeros((4, 4), dtype=np.uint8)
            mask[1, 2] = 255
            Image.fromarray(mask).save(temp_path / "out_0000.png")

            volume = mask_reconstruction.load_binary_mask_series(temp_path)
            points = mask_reconstruction.volume_to_point_cloud(volume)
            output = temp_path / "mask_point_cloud.ply"
            mask_reconstruction.write_ascii_ply_points(points, output)

            text = output.read_text(encoding="utf-8")

        self.assertEqual(volume.shape, (1, 4, 4))
        self.assertEqual(points.tolist(), [[2.0, 1.0, 0.0]])
        self.assertIn("element vertex 1", text)


if __name__ == "__main__":
    unittest.main()
