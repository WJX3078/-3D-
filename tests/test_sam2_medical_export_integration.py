import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Sam2MedicalExportIntegrationTests(unittest.TestCase):
    def test_backend_caches_streamed_masks_and_exposes_export_routes(self):
        predictor = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/backend/server/inference/predictor.py"
        ).read_text(encoding="utf-8")
        app = (
            PROJECT_ROOT / "sam2-weight_map/demo/backend/server/app.py"
        ).read_text(encoding="utf-8")

        self.assertIn("RLEMaskVolumeStore", predictor)
        self.assertIn("record_mask_response", predictor)
        self.assertIn("require_complete=True", predictor)
        self.assertIn('"/api/segmentations/export"', app)
        self.assertIn('"/exports/<path:path>"', app)
        self.assertIn('"dicom": dicom_summary', app)

    def test_frontend_has_export_action_and_result_status(self):
        component = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/frontend/src/medical/MedicalExportButton.tsx"
        )
        client = (
            PROJECT_ROOT
            / "sam2-weight_map/demo/frontend/src/medical/medicalExport.ts"
        )

        self.assertTrue(component.is_file())
        self.assertTrue(client.is_file())
        source = component.read_text(encoding="utf-8")
        self.assertIn("导出 3D", source)
        self.assertIn("Dice", source)
        self.assertIn("DICOM", source)
        self.assertIn("showModal()", source)
        self.assertIn("ref={dialogRef}", source)
        self.assertIn("w-[min(92vw,640px)]", source)


if __name__ == "__main__":
    unittest.main()
