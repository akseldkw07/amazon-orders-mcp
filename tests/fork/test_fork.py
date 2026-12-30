"""Fork-local tests (docs/FORK.md): tool annotations, the pinned sign-in command, and the deploy script."""

import asyncio
import importlib.util
from pathlib import Path
from types import ModuleType

from amazonorders_mcp import session
from amazonorders_mcp.server import create_server

ROOT = Path(__file__).resolve().parents[2]
CHANGES_SOMETHING_HERE = {"sign_in", "update_config"}


def _deploy() -> ModuleType:
    spec = importlib.util.spec_from_file_location("deploy", ROOT / "scripts" / "deploy.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_tool_sets_all_four_hints() -> None:
    for tool in asyncio.run(create_server().list_tools()):
        assert tool.annotations, tool.name
        hints = tool.annotations
        assert None not in (
            hints.read_only_hint,
            hints.destructive_hint,
            hints.idempotent_hint,
            hints.open_world_hint,
        ), tool.name


def test_only_known_tools_can_change_anything() -> None:
    # A new upstream tool that isn't read-only fails here, so it gets reviewed before it is used.
    tools = asyncio.run(create_server().list_tools())
    assert {t.name for t in tools if not (t.annotations and t.annotations.read_only_hint)} == CHANGES_SOMETHING_HERE


def test_sign_in_advice_runs_the_locked_version() -> None:
    # `uvx amazon-orders` would download and run the newest release, which nobody here has reviewed.
    for command in (session.SIGN_IN_COMMAND, session.HEADLESS_SIGN_IN_COMMAND):
        assert "uvx" not in command
        assert Path(command.split(" login")[0]).name == "amazon-orders"


def test_deploy_stops_only_this_checkouts_server() -> None:
    server = f"{ROOT}/.venv/bin/amazon-orders-mcp"
    ps = "\n".join(
        [
            f"  11 {ROOT}/.venv/bin/python3 {server}",
            f"  12 node /x/mcp-utils/dist/compat/cli.js --name amazon-orders -- {server}",
            "  13 /elsewhere/.venv/bin/python3 /elsewhere/.venv/bin/amazon-orders-mcp",
            f"  14 vim {server}.txt",
        ]
    )
    assert _deploy().server_pids(ps) == [11]
