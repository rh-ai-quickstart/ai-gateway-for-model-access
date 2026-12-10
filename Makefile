.PHONY: help project deploy verify-deploy undeploy test test-lint

RELEASE ?= ai-gateway
PROJECT ?= ai-gateway
PYTHON ?= python3

help: ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'

project: ## Create or select the OpenShift project
	@oc project $(PROJECT) >/dev/null 2>&1 || oc new-project $(PROJECT)

deploy: project ## Install or upgrade the quickstart
	helm upgrade --install $(RELEASE) ./chart --namespace $(PROJECT) \
	  $(if $(MODEL_ENDPOINT),--set model.endpoint=$(MODEL_ENDPOINT)) \
	  $(if $(MODEL_API_KEY),--set model.api_key=$(MODEL_API_KEY)) \
	  $(if $(MODEL_NAME),--set model.name=$(MODEL_NAME)) \
	  $(if $(MODEL_PORT),--set model.port=$(MODEL_PORT)) \
	  $(if $(ALLOW_PRIVATE_ENDPOINTS),--set praxis.allow_private_endpoints=$(ALLOW_PRIVATE_ENDPOINTS)) \
	  --wait

verify-deploy: ## Prove an application reaches the model through the gateway
	helm test $(RELEASE) --namespace $(PROJECT)

undeploy: ## Remove the release
	helm uninstall $(RELEASE) --namespace $(PROJECT)

test: ## Run the offline test suite
	$(PYTHON) -m pytest -q

test-lint: ## Parse every YAML document and render the chart
	@$(PYTHON) -c 'import pathlib,yaml; files=[p for p in pathlib.Path(".").rglob("*.yaml") if "node_modules" not in p.parts and ".git" not in p.parts and not ("chart" in p.parts and "templates" in p.parts)]; [list(yaml.safe_load_all(p.read_text())) for p in files]; print(f"YAML: {len(files)} files valid")'
	@helm template $(RELEASE) ./chart >/dev/null
	@echo "Chart: renders"
