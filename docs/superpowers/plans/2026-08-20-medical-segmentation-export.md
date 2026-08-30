# Medical segmentation export implementation plan

1. Add failing unit tests for metrics, DICOM geometry, marching cubes, volume
   artifacts, and SAM2 mask caching.
2. Implement the reusable `medical3d` core and offline CLI.
3. Cache RLE masks in inference sessions and add export/download API routes.
4. Add the frontend export control and result panel.
5. Add synthetic validation fixtures and run the complete pipeline.
6. Update dependencies and usage documentation, then run backend tests,
   frontend checks, and a live API smoke test.
