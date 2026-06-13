PYTHON ?= python3
BACKEND_PORT ?= 7263
FRONTEND_PORT ?= 7262
DATA_ROOT ?= CT图像
OUTPUT_ROOT ?= output

.PHONY: workflow workflow-fast demo test audit

workflow:
	$(PYTHON) run_reproducible_workflow.py --data-root "$(DATA_ROOT)" --output-root "$(OUTPUT_ROOT)" --backend-port $(BACKEND_PORT) --frontend-port $(FRONTEND_PORT)

workflow-fast:
	$(PYTHON) run_reproducible_workflow.py --data-root "$(DATA_ROOT)" --output-root "$(OUTPUT_ROOT)" --backend-port $(BACKEND_PORT) --frontend-port $(FRONTEND_PORT) --skip-frontend-build --skip-backend-smoke

demo:
	./start_complete_demo.sh --data-root "$(DATA_ROOT)" --output-root "$(OUTPUT_ROOT)" --backend-port $(BACKEND_PORT) --frontend-port $(FRONTEND_PORT)

test:
	$(PYTHON) tests/test_reproducible_workflow.py

audit:
	$(PYTHON) scripts/audit_project.py
