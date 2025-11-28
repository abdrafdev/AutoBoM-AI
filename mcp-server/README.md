# AutoBoM MCP Server

Minimal MCP server that parses DXF drawings (DWG supported via external conversion) to expose structured data for AutoBoM AI.

Features
- Tools
  - read_drawing_summary(file_path): layers and approximate extents
  - extract_entities(file_path, entity_types=["INSERT","LWPOLYLINE","HATCH"]): blocks, pipes by layer length, drip areas
- Implementation: ezdxf for parsing, light geometry helpers

Assumptions
- Prototype expects DXF input. For DWG, convert to DXF first (e.g., ODA File Converter) before use.
- Units are treated as drawing units (often meters for site plans). No automatic unit conversion.

Quick start
1) Create a virtual environment and install:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -e .[dev]
   ```
2) Run tests:
   ```powershell
   pytest
   ```
3) Launch the server (stdio MCP):
   ```powershell
   python -m mcp_server.main
   ```
   The server is intended to be launched by an MCP-compatible host (or a client you write) over stdio.

Sample DXF generator (optional)
```powershell
python .\scripts\create_sample_dxf.py ..\data\sample.dxf
```
