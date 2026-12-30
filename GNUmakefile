# Fork-local entry points for the shared MCP hooks (docs/FORK.md). GNU make reads this file
# instead of upstream's Makefile, so that one stays untouched; every other target goes to it.
# `make test` is what the pre-push hook runs (mcp-utils/precommit/hooks/run-tests).
.PHONY: test deploy

test:
	uv run --locked pytest -q

deploy:
	uv run --locked python scripts/deploy.py

%:
	@$(MAKE) -f Makefile $@
