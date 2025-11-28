from __future__ import annotations

from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP

from .dwg_parser import extract_entities as parse_extract_entities
from .dwg_parser import read_drawing_summary as parse_read_drawing_summary


def _make_server() -> FastMCP:
    # Handle API differences across mcp versions by trying multiple signatures
    try:
        return FastMCP(
            name="autobom-dwg-processor",
            version="0.1.0",
            description="Parses DXF drawings and exposes AutoBoM-friendly structured data.",
        )
    except TypeError:
        try:
            return FastMCP(
                name="autobom-dwg-processor",
                description="Parses DXF drawings and exposes AutoBoM-friendly structured data.",
            )
        except TypeError:
            return FastMCP()


server = _make_server()


@server.tool()
def ping() -> str:
    """Health check."""
    return "pong"


@server.tool()
def read_drawing_summary(file_path: str) -> Dict[str, Any]:
    """Return layers, entity counts, and approximate extents of the given DXF file.

    Args:
        file_path: Path to a DXF file (DWG is not supported directly by ezdxf).
    """
    return parse_read_drawing_summary(file_path)


@server.tool()
def extract_entities(
    file_path: str,
    entity_types: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Extract blocks (INSERT), polylines (LWPOLYLINE) and hatches (HATCH) from DXF.

    Args:
        file_path: Path to DXF file.
        entity_types: Optional filter of entity DXF types, e.g., ["INSERT","LWPOLYLINE","HATCH"].
    """
    return parse_extract_entities(file_path, entity_types)


def cli() -> None:
    """Console entry point to run the MCP server over stdio."""
    server.run()


if __name__ == "__main__":
    # Runs an MCP stdio server. Intended to be launched by an MCP-capable host or client.
    cli()
