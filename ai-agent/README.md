# AutoBoM AI Agent

Generates a Bill of Materials (BoM) for garden irrigation from DXF extraction results.

- Default: heuristic mapping from extracted blocks/layers to BoM items
- Optional: LLM mapping (OpenAI) if `OPENAI_API_KEY` is present
- Output JSON validated by `ai_agent/schemas/bom.schema.json`

## Install (same venv as MCP server)
```powershell
pip install -e ..\mcp-server[server]   # only if you want to run the MCP server
pip install -e .[llm]                   # add [llm] only if using OpenAI
```

## Usage
```powershell
# Heuristic only
autobom-agent --file ..\data\sample.dxf --out ..\data\output_bom.json --no-llm

# With LLM (set OPENAI_API_KEY in environment or .env)
autobom-agent --file ..\data\sample.dxf --out ..\data\output_bom.json
```

## JSON schema
See `ai_agent/schemas/bom.schema.json`.
