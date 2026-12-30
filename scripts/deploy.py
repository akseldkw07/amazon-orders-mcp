"""Deploy this checkout (fork-local, see docs/FORK.md). Standard library only.

Run by the shared post-merge hook on main (mcp-utils/precommit/hooks/post-merge), or by hand:
`make deploy`. Installs the locked dependencies, then stops the running MCP server; mcp-compat
(which Claude Desktop talks to) starts the new code on the next tool call.
"""

import os
import signal
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / ".venv" / "bin" / "amazon-orders-mcp"


def server_pids(ps_output: str) -> list[int]:
    """PIDs of this checkout's MCP server in `ps -axo pid=,args=` output, never the mcp-compat
    proxy in front of it, whose arguments also hold the server's path."""
    pids = []
    for line in ps_output.splitlines():
        pid, _, args = line.strip().partition(" ")
        if args.strip().endswith(f" {SERVER}") and "compat/cli.js" not in args:
            pids.append(int(pid))
    return pids


def main() -> None:
    subprocess.run(["uv", "sync", "--locked"], cwd=ROOT, check=True)
    ps = subprocess.run(["ps", "-axo", "pid=,args="], capture_output=True, text=True, check=True)
    pids = server_pids(ps.stdout)
    for pid in pids:
        os.kill(pid, signal.SIGTERM)
    print(f"Deployed: locked dependencies installed; stopped {len(pids)} MCP server process(es).", file=sys.stderr)


if __name__ == "__main__":
    main()
