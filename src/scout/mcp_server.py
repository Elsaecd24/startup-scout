"""MCP server: lets an AI assistant (Claude Desktop, Cursor, an agent...) use Startup Scout as tools.

Run it with:  uv run scout-mcp
(see README for the Claude Desktop configuration)
"""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from .config import DEFAULT_MODEL
from .fetch import Fetcher
from .registry import search_registry

server = MCPServer(
    "startup-scout",
    instructions="Research French startups: sourced investor profiles, verified against the official registry.",
)


@server.tool()
def research_startup(name: str, website: str, mode: str = "multi") -> str:
    """Research a French startup from its name and website. Returns an investment memo in French
    with numbered sources, followed by the verification checks."""
    from .research import research

    result = research(name, website, model=DEFAULT_MODEL, mode=mode)
    if result["error"]:
        return f"Research failed: {result['error']}"
    checks = "\n".join(f"- [{c['level']}] {c['message']}" for c in result["checks"])
    return f"{result['memo']}\n\n### Vérifications\n{checks}"


@server.tool()
def search_french_registry(query: str) -> list[dict]:
    """Search the official French company registry by company name, brand, founder name or SIREN."""
    records = search_registry(Fetcher(), query, limit=5)
    return [{k: v for k, v in r.to_dict().items() if k != "finances"} for r in records]


def main() -> None:
    server.run()  # stdio transport, what desktop assistants expect


if __name__ == "__main__":
    main()
