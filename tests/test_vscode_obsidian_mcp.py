"""
tests/test_vscode_obsidian_mcp.py — mcp.json gerado pelo scaffold inclui obsidian.

O registro de sessão é feito no vault Obsidian via MCP ``obsidian`` (ponte stdio
``~/.claude/mcp/mcp_obsidian_bridge.py`` para o MCP nativo do plugin Local REST
API); todo projeto gerado precisa do servidor, com credenciais apenas via
``${env:...}``. O antigo ``obsidian-rest`` (``mcp-obsidian``) foi aposentado.
"""

from __future__ import annotations

import pytest

from scripts.lib.vscode import _ALL_MCP_SERVERS, _MCP_BY_DOMAIN

_BRIDGE_ENV_KEYS = ("OBSIDIAN_API_KEY", "OBSIDIAN_HOST", "OBSIDIAN_CA_CERT")


@pytest.mark.parametrize("domain", sorted(_MCP_BY_DOMAIN))
def test_every_domain_includes_obsidian(domain: str) -> None:
    assert "obsidian" in _MCP_BY_DOMAIN[domain]


@pytest.mark.parametrize("domain", sorted(_MCP_BY_DOMAIN))
def test_no_domain_uses_retired_obsidian_rest(domain: str) -> None:
    assert "obsidian-rest" not in _MCP_BY_DOMAIN[domain]


def test_obsidian_rest_server_is_retired() -> None:
    assert "obsidian-rest" not in _ALL_MCP_SERVERS


def test_obsidian_runs_local_bridge_with_uv() -> None:
    server = _ALL_MCP_SERVERS["obsidian"]

    assert server["command"] == "uv"
    assert server["args"][:3] == ["run", "--quiet", "--script"]
    assert server["args"][3].endswith("/.claude/mcp/mcp_obsidian_bridge.py")
    assert "mcp-obsidian" not in server["args"]


def test_obsidian_reads_credentials_only_from_env() -> None:
    env = _ALL_MCP_SERVERS["obsidian"]["env"]

    assert set(env) == set(_BRIDGE_ENV_KEYS)
    for key in _BRIDGE_ENV_KEYS:
        assert env[key] == f"${{env:{key}}}"


def test_obsidian_has_no_protocol_override() -> None:
    assert "OBSIDIAN_PROTOCOL" not in _ALL_MCP_SERVERS["obsidian"]["env"]
