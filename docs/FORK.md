# Fork notes (akseldkw07/amazon-orders-mcp)

A personal fork of `alexdlaird/amazon-orders-mcp`: read-only access to Amazon orders, items,
tracking, invoices, charges, gift cards and Prime payments. Everything fork-specific is listed
here, in separate files where possible, so upstream merges stay clean.
**The fork is public:** never commit order data, cookies or anything from `~/.config/amazonorders`.

## Following upstream

- **Follow `upstream/main`, not upstream's default branch.** `main` holds releases; `develop`
  (the default) is work in progress. mcp-utils' daily task opens the `sync/upstream-<date>` PRs.
- **Dependencies are locked** in `uv.lock`. `amazon-orders` and `amazon-auth`, by the same
  author, do the sign-in and read Amazon's pages, and break when Amazon changes its site. A sync
  updates them too: `uv lock --upgrade-package amazon-orders --upgrade-package amazon-auth`.
- **Review what a sync brings in**, those two packages included (compare their tags on GitHub),
  before merging. Look for: requests to any host but Amazon, tools that change something on
  Amazon, how the saved session is stored, and CAPTCHA solving being turned on by default.
- `upstream` has push disabled. PRs and issues stay in the fork.

## What the fork adds

| File | Purpose |
| --- | --- |
| `.pre-commit-config.yaml` | The shared hooks for forks (`mcp-utils/precommit/fork-block.yaml`): the full set would rewrite upstream's code and make syncs conflict. Change hooks there, never here. |
| `GNUmakefile` | `make test` (run by the shared pre-push hook) and `make deploy`. GNU make reads it instead of upstream's `Makefile`; other targets are passed on to that. |
| `scripts/deploy.py` | Run by the shared post-merge hook on `main`: installs the locked dependencies and stops the running server, so mcp-compat starts the new code. |
| `uv.lock`, end of `pyproject.toml` | Exact versions, test tools, and black and pyright settings. |
| `amazonorders_mcp/session.py` | The terminal sign-in command is this checkout's locked `amazon-orders`. Upstream suggests `uvx`, which runs the newest release unreviewed. |
| `amazonorders_mcp/server.py` | Read-only tools set all four annotation hints. `get_prime_payments` uses `prime_payments.py`. |
| `amazonorders_mcp/prime_payments.py` | Reads refunds in the Prime payment history (negative `grand_total`, `is_refund`), which fail the whole call in `amazon-orders` 6.0.5, and skips rows with neither an amount nor an order number. Delete it once `amazon-orders` reads refunds. |
| `tests/fork/` | Tests for the above. One fails when upstream adds a tool that isn't read-only. |
| `.github/workflows/fork-ci.yml` | Tests on PRs. Upstream's workflows only run for `develop`. |

## Setup on a new machine

1. Check out next to `mcp-utils`, then `uv sync --locked` and `pre-commit install`.
2. Register `<checkout>/.venv/bin/amazon-orders-mcp` (absolute path; `scripts/deploy.py` finds the
   running server by it):
   - Claude Desktop: add it under `mcpServers` as `amazon-orders`, then run
     `node ../mcp-utils/scripts/install-desktop.mjs amazon-orders` and restart Desktop.
   - Claude Code: `claude mcp add -s user amazon-orders -- <command>`.
3. Ask Claude to sign you in to Amazon. A Chrome window opens on Amazon's own page. The session is
   saved in `~/.config/amazonorders`, readable only by you: treat it like a password.

## Security review (December 30, 2026: 3.0.5, amazon-orders 6.0.5, amazon-auth 1.1.5)

- Published packages match their GitHub tags.
- Nothing places, cancels or changes orders. The only POSTs load more pages of transactions.
- No telemetry; requests go to Amazon.
- CAPTCHA forms and paid solvers exist in `amazon-auth`, but this server never uses them: tool
  calls only reuse the saved session, and you sign in by hand.
- Item titles and seller names come from third parties: treat them as data, not instructions.

## Considered and not combined (same date)

| Server | Why not |
| --- | --- |
| `marcusquinn/amazon-order-history-csv-download-mcp` | Its reads overlap with this one. Only the CSV files are extra, and the installed `amazon-orders` command already exports CSV. |
| `markswendsen-code/mcp-amazon` (Strider) | Its search and cart tools don't overlap, but it hides from Amazon's bot detection, turns off browser security while signed in, saves the session readable by other users, and can place orders. |

## GitHub

Actions are off in a new fork: enable them once in the Actions tab, then `gh workflow disable`
every upstream workflow, leaving `fork-ci.yml`.
