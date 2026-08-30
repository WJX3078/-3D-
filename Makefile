PYTHON ?= python3
BACKEND_PORT ?= 7263
FRONTEND_PORT ?= 7262
DATA_ROOT ?= CT图像
OUTPUT_ROOT ?= output
DICOM_DIR ?=

.PHONY: workflow workflow-fast demo test test-all synthetic-validation audit

workflow:
	$(PYTHON) run_reproducible_workflow.py --data-root "$(DATA_ROOT)" --output-root "$(OUTPUT_ROOT)" --backend-port $(BACKEND_PORT) --frontend-port $(FRONTEND_PORT)

workflow-fast:
	$(PYTHON) run_reproducible_workflow.py --data-root "$(DATA_ROOT)" --output-root "$(OUTPUT_ROOT)" --backend-port $(BACKEND_PORT) --frontend-port $(FRONTEND_PORT) --skip-frontend-build --skip-backend-smoke

demo:
	./start_complete_demo.sh --data-root "$(DATA_ROOT)" --output-root "$(OUTPUT_ROOT)" --backend-port $(BACKEND_PORT) --frontend-port $(FRONTEND_PORT) $(if $(DICOM_DIR),--dicom-dir "$(DICOM_DIR)",)

test:
	$(PYTHON) -m unittest discover -s tests

test-all: test
	cd sam2-weight_map/demo/frontend && npm run test:unit && npm run lint && npm run build
	bash -n start_sam2_backend.sh start_complete_demo.sh

synthetic-validation:
	$(PYTHON) scripts/run_synthetic_medical_validation.py

audit:
	$(PYTHON) scripts/audit_project.py
