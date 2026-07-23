"""Model Context Protocol (MCP) Client Transport Bridge."""

import logging
from typing import Dict, Any
import httpx


class MCPClientBridge:
    """Client transport for invoking standardized MCP tool endpoints over JSON-RPC 2.0 protocol."""

    def __init__(self, server_url: str):
        self.server_url = server_url.rstrip("/")

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Performs a standard MCP tools/call JSON-RPC request."""
        payload = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments,
            },
            "id": 1,
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(f"{self.server_url}/call", json=payload)
                if response.status_code == 200:
                    data = response.json()
                    return data.get("result", {})
                else:
                    return {"error": f"MCP HTTP Error {response.status_code}: {response.text}"}
        except Exception as e:
            logging.warning(f"MCP server unavailable at {self.server_url}: {e}. Falling back to internal handler.")
            return {"status": "FALLBACK", "message": f"Local fallback triggered ({e})"}
