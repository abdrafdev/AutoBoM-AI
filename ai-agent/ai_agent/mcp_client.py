from __future__ import annotations

import json
import subprocess
import sys
import time
from typing import Any, Dict


class MCPStdioClient:
    """Very small JSON-RPC client for the local autobom-mcp stdio server.

    Usage:
        with MCPStdioClient() as c:
            result = c.call_tool("extract_entities", {"file_path": path})

    Notes:
        - Falls back to `python -m mcp_server.main` if `autobom-mcp` is not on PATH.
        - Implements only what we need (initialize, notifications/initialized, tools/call).
    """

    def __init__(self, exe: str = "autobom-mcp") -> None:
        self.exe = exe
        self.proc: subprocess.Popen[str] | None = None

    def __enter__(self) -> "MCPStdioClient":
        # text=True => str I/O; bufsize=1 for line buffering
        try:
            self.proc = subprocess.Popen(
                [self.exe],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
        except FileNotFoundError:
            # Fallback: launch the module with the same Python executable
            self.proc = subprocess.Popen(
                [sys.executable, "-m", "mcp_server.main"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
        # Basic handshake
        self._send({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "clientInfo": {"name": "autobom-agent", "version": "0.1.0"},
                "protocolVersion": "2024-11-05",
                "capabilities": {},
            },
        })
        self._read_until_id(1)
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            if self.proc and self.proc.stdin:
                # close stdin to let the server exit
                self.proc.stdin.close()
        finally:
            if self.proc:
                try:
                    self.proc.terminate()
                except Exception:
                    pass

    def _send(self, msg: Dict[str, Any]) -> None:
        """Write one JSON-RPC message (JSON line) to the server stdin."""
        assert self.proc and self.proc.stdin
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def _read_until_id(self, req_id: int) -> Dict[str, Any]:
        """Block until a line with matching id arrives or we time out."""
        assert self.proc and self.proc.stdout
        # very small loop; server replies quickly for these methods
        deadline = time.time() + 30
        while time.time() < deadline:
            line = self.proc.stdout.readline()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except Exception:
                continue
            if msg.get("id") == req_id:
                return msg
        raise TimeoutError(f"Timed out waiting for response id={req_id}")

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        req_id = 2
        self._send({
            "jsonrpc": "2.0",
            "id": req_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        })
        msg = self._read_until_id(req_id)
        if "error" in msg:
            raise RuntimeError(f"MCP error: {msg['error']}")
        result = msg.get("result") or {}
        # Prefer structuredContent; else attempt to parse first text block
        if "structuredContent" in result and isinstance(result["structuredContent"], dict):
            return result["structuredContent"]
        content = result.get("content")
        if isinstance(content, list) and content:
            try:
                txt = content[0].get("text", "")
                return json.loads(txt)
            except Exception:
                pass
        raise RuntimeError("No structured content returned from MCP tool")


def extract_entities_via_mcp(file_path: str) -> Dict[str, Any]:
    """Helper for one-shot extract_entities over MCP stdio."""
    with MCPStdioClient() as c:
        data = c.call_tool("extract_entities", {"file_path": file_path})
    # Server wraps structured content under key 'result'
    if "result" in data and isinstance(data["result"], dict):
        return data["result"]
    return data
