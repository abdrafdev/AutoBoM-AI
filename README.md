# AutoBoM AI Prototype

**AutoBoM AI** is an intelligent tool designed to automate the extraction of Bill of Materials (BoM) from CAD drawings (DXF format). It bridges the gap between raw geometry and structured cost estimation by combining robust geometric parsing with flexible AI/heuristic logic.

## 🏗 Architecture

The project follows a modular **Client-Server** architecture based on the [Model Context Protocol (MCP)](https://modelcontextprotocol.io/):

1.  **MCP Server (`mcp-server`)**:
    *   **Role**: The "Eyes". It reads DXF files and extracts raw entities (Blocks, Polylines, Hatches).
    *   **Tech**: Python, `ezdxf`, `mcp`.
    *   **Capabilities**: Handles complex geometry parsing, layer filtering, and spatial indexing.

2.  **AI Agent (`ai-agent`)**:
    *   **Role**: The "Brain". It consumes the raw data from the server and interprets it into a BoM.
    *   **Tech**: Python, `pydantic`, `openai` (optional).
    *   **Logic**:
        *   **Heuristic Mode (Default)**: Uses configurable Regex patterns to map layers (e.g., "PIPE_DN25") and blocks (e.g., "SPRINKLER") to items.
        *   **LLM Mode (Optional)**: Uses OpenAI's GPT models to intelligently categorize ambiguous items.

## 📂 Project Structure

```text
/
├── mcp-server/             # The DXF Parsing Engine
│   ├── src/mcp_server/
│   │   ├── dwg_parser.py   # Core parsing logic (ezdxf)
│   │   └── main.py         # MCP Server entry point
│   ├── scripts/
│   │   └── create_sample_dxf.py  # Utility to generate test data
│   └── pyproject.toml
├── ai-agent/               # The BoM Generation Logic
│   ├── ai_agent/
│   │   ├── agent.py        # Business logic (Heuristic + LLM)
│   │   ├── cli.py          # Command-line interface
│   │   └── config.py       # Default configuration
│   ├── .env.example        # Template for API keys
│   └── pyproject.toml
├── data/                   # Input/Output directory
│   └── sample.dxf          # Generated test file
└── README.md
```

## 🚀 Getting Started

### Prerequisites
*   Python 3.9 or higher.
*   (Optional) An OpenAI API Key if you want to use the LLM features.

### Installation

1.  **Create a Virtual Environment**:
    ```powershell
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    ```

2.  **Install Components**:
    Install both the server and agent in "editable" mode so changes are reflected immediately.
    ```powershell
    pip install -e .\mcp-server
    pip install -e .\ai-agent[llm]
    ```

## 🏃‍♂️ Usage

### 1. Generate Test Data
First, create a sample DXF file to test with.
```powershell
python .\mcp-server\scripts\create_sample_dxf.py .\data\sample.dxf
```

### 2. Run the Agent (Heuristic Mode)
This is the fastest method. It uses regex rules to identify pipes and sprinklers.
```powershell
autobom-agent --file .\data\sample.dxf --out .\data\result.json
```
*Check `data\result.json` to see the generated Bill of Materials.*

### 3. Run with LLM (Optional)
To use GPT-4o for smarter categorization:
1.  Copy the environment file:
    ```powershell
    copy .\ai-agent\.env.example .\ai-agent\.env
    ```
2.  Edit `.env` and add your `OPENAI_API_KEY`.
3.  Run without the `--no-llm` flag:
    ```powershell
    autobom-agent --file .\data\sample.dxf --out .\data\result_llm.json
    ```

### 4. Custom Configuration
You can override the default naming conventions (e.g., if your layers are named "WATER_25mm" instead of "DN25") by creating a `config.json`:

**Example `config.json`**:
```json
{
  "patterns": {
    "sprinkler_blocks": ["MY_SPRINKLER", "HEAD_TYPE_A"]
  },
  "diameter_regex": "WATER_(\\d+)mm",
  "drip_line_spacing_m": 0.5
}
```

**Run with config**:
```powershell
autobom-agent --file .\data\sample.dxf --out .\data\custom.json --config .\config.json
```

## 🛠 Development

### Running Tests
To run the unit tests for the parser:
```powershell
pytest .\mcp-server\tests
```

### Troubleshooting
*   **FileNotFoundError**: Ensure you are providing the **absolute path** or correct relative path to your DXF file.
*   **"autobom-agent is not recognized"**: Make sure your virtual environment is activated (`.venv\Scripts\Activate.ps1`).
