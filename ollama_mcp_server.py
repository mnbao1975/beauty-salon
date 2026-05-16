"""
Ollama MCP Server
Exposes local Ollama models as MCP tools so Kiro can call them.
"""

import asyncio
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
import ollama

app = Server("ollama-mcp")


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="ollama_chat",
            description=(
                "Send a prompt to a locally running Ollama model and get a response. "
                "Use this to leverage local LLMs for tasks like summarization, reasoning, agentic workflows, multimodal understanding, "
                "translation, or any text task except code-related tasks. Uses gemma4:e4b by default."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "model": {
                        "type": "string",
                        "description": "Ollama model name to use (e.g. 'gemma4:e4b', 'llama3', 'mistral')",
                        "default": "gemma4:e4b",
                    },
                    "prompt": {
                        "type": "string",
                        "description": "The user message / prompt to send to the model",
                    },
                    "system": {
                        "type": "string",
                        "description": "Optional system prompt to set the model's behavior",
                    },
                },
                "required": ["prompt"],
            },
        ),
        Tool(
            name="ollama_code",
            description=(
                "Send a code-related prompt to a locally running Ollama model optimized for coding. "
                "Use this for code generation, code review, code validation, refactoring, debugging, "
                "and any other programming tasks. Uses qwen3.5:9b-nvfp4 by default."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "The code-related prompt to send to the model",
                    },
                    "system": {
                        "type": "string",
                        "description": "Optional system prompt to set the model's behavior (e.g. 'You are an expert Python developer')",
                    },
                },
                "required": ["prompt"],
            },
        ),
        Tool(
            name="ollama_list_models",
            description="List all locally available Ollama models.",
            inputSchema={
                "type": "object",
                "properties": {},
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[TextContent]:
    if name == "ollama_list_models":
        models = ollama.list()
        model_names = [m.model for m in models.models]
        return [TextContent(type="text", text="\n".join(model_names) or "No models found.")]

    if name == "ollama_chat":
        model = arguments.get("model", "gemma4:e4b")
        prompt = arguments["prompt"]
        system = arguments.get("system")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = ollama.chat(model=model, messages=messages)
        return [TextContent(type="text", text=response.message.content)]

    if name == "ollama_code":
        prompt = arguments["prompt"]
        system = arguments.get("system")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = ollama.chat(model="qwen3.5:9b-nvfp4", messages=messages)
        return [TextContent(type="text", text=response.message.content)]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())