import asyncio
from contextlib import AsyncExitStack
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
import logging

logging.getLogger("mcp").setLevel(logging.WARNING)

class MCPHTTPClient:
    """Base MCP HTTP client with pure protocol logic - no GUI dependencies."""

    def __init__(self, server_url: str, roots_dir: str):
        self.server_url = server_url
        self.roots_dir = roots_dir
        self.session = None
        self.exit_stack = AsyncExitStack()
        self._connected = False

    async def connect(self):
        """Connect to HTTP MCP Server via streamable HTTP. Safe to call multiple times."""
        if self._connected:
            return  # Already connected

        mcp_url = f"{self.server_url}/mcp"
        read, write, _ = await self.exit_stack.enter_async_context(streamablehttp_client(mcp_url))
        self.session = await self.exit_stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        self._connected = True

    async def list_tools(self):
        """List all available tools from the server."""
        if not self._connected:
            await self.connect()
        return await self.session.list_tools()
    
    async def call_tool(self, tool_name: str, arguments: dict):
        """Call a tool by name with the given arguments."""
        if not self._connected:
            await self.connect()
        return await self.session.call_tool(tool_name, arguments)
    
    async def list_resources(self):
        """List all available resource templates from the HTTP server."""
        if not self._connected:
            await self.connect()
        return await self.session.list_resource_templates()
    
    async def read_resource(self, uri: str):
        """Read a resource by URI from the HTTP server."""
        if not self._connected:
            await self.connect()
        return await self.session.read_resource(uri)

    async def list_prompts(self):
        """List all available prompts from the HTTP server."""
        if not self._connected:
            await self.connect()
        return await self.session.list_prompts()
    
    async def get_prompt(self, prompt_name: str, arguments: dict):
        """Get a rendered prompt template from the HTTP server."""
        if not self._connected:
            await self.connect()
        return await self.session.get_prompt(prompt_name, arguments)
    
    async def close(self):
        """Clean up resources and close the connection."""
        if self.session:
            await self.session.close()
        await self.exit_stack.aclose()