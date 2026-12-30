PYTHON ?= python3
SCRIPT_DIR := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

.PHONY: help telegram-updates

help: ## Show available temporary utilities
	@awk 'BEGIN {FS = ":.*## "} /^[a-zA-Z0-9_-]+:.*## / {printf "%-20s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

telegram-updates: ## List bot update chat identities without message bodies or tokens
	$(PYTHON) "$(SCRIPT_DIR)inspect_telegram_updates.py"
