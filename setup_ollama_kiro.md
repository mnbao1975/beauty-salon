# Setting Up Ollama MCP Server in Kiro

Build a custom Python MCP server that exposes local Ollama models to Kiro, letting you harness free local inference while still using Kiro's Bedrock‑powered reasoning.

> **TL;DR**
> 1. Install Ollama & pull a model.
> 2. Create a Python virtual environment and install `mcp` & `ollama`.
> 3. Drop the `ollama_mcp_server.py` script into your project.
> 4. Add an MCP configuration (`.kiro/settings/mcp.json`).
> 5. Add a steering file (`.kiro/steering/ollama-default.md`) so Kiro routes to Ollama automatically.
> 6. Restart Kiro → Done.

---

## Table of Contents

- [Prerequisites](#prerequisites)
- [Architecture Overview](#architecture-overview)
- [Step-by-Step Setup](#step-by-step-setup)
  - [1. Install Ollama](#1-install-ollama)
  - [2. Create a Python Virtual Environment](#2-create-a-python-virtual-environment)
  - [3. Install Python Dependencies](#3-install-python-dependencies)
  - [4. Add the MCP Server Script](#4-add-the-mcp-server-script)
  - [5. Configure Kiro MCP](#5-configure-kiro-mcp)
  - [6. Launch & Verify](#6-launch--verify)
- [Set Ollama as Default via Steering](#set-ollama-as-default-via-steering)
- [Usage Examples](#usage-examples)
- [Cost & Performance Notes](#cost--performance-notes)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)

---

## Prerequisites

| Item | Minimum Version | Notes |
|------|-----------------|-------|
| **Ollama** | Latest | [Download](https://ollama.com/download) |
| **Python** | 3.10+ | Used for the MCP server script |
| **Kiro IDE** | Latest | Built on Amazon Bedrock |
| **AWS Account** | — | Bedrock credits used only by Kiro, not Ollama |

---

## Architecture Overview

```
┌───────────────────────┐
│      Kiro IDE         │
│  (Bedrock inference)  │
└────────────┬──────────┘
             │ MCP Tool Call
┌────────────▼──────────┐
│  ollama_mcp_server.py │
│  (Python MCP Server)  │
└────────────┬──────────┘
             │ Local HTTP
┌────────────▼──────────┐
│        Ollama         │
│  (Local LLM runtime)  │
└───────────────────────┘
```

1. You ask Kiro something.
2. Kiro decides to delegate the inference to a local model.
3. Kiro invokes the `ollama_chat` MCP tool.
4. The MCP server forwards the prompt to the local Ollama instance.
5. Ollama generates a response and returns it to Kiro.
6. Kiro presents the answer to you.

---

## Step-by-Step Setup

### 1. Install Ollama

```bash
# macOS
brew install ollama

# Ubuntu / Debian
curl -fsSL https://ollama.com/install.sh | sh

# Verify
ollama version
```

Start the Ollama daemon:

```bash
ollama serve
```

Pull a model:

```bash
ollama pull gpt-oss:20b
# or
ollama pull llama3
ollama pull mistral
```

---

### 2. Create a Python Virtual Environment

```bash
cd /path/to/your/project
python -m venv .venv

# Activate (macOS/Linux)
source .venv/bin/activate

# Activate (Windows)
.venv\Scripts\activate
```

---

### 3. Install Python Dependencies

```bash
pip install --upgrade pip
pip install mcp==1.27.1 ollama==0.6.2
```

---

### 4. Add the MCP Server Script

Create `ollama_mcp_server.py` at your project root:

```python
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
                "Use this to leverage local LLMs for tasks like summarization, code generation, "
                "translation, or any text task."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "model": {
                        "type": "string",
                        "description": "Ollama model name to use (e.g. 'gpt-oss:20b', 'llama3', 'mistral')",
                        "default": "gpt-oss:20b",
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
        model = arguments.get("model", "gpt-oss:20b")
        prompt = arguments["prompt"]
        system = arguments.get("system")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        response = ollama.chat(model=model, messages=messages)
        return [TextContent(type="text", text=response.message.content)]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
```

---

### 5. Configure Kiro MCP

Create `.kiro/settings/mcp.json` (create directories if needed):

```bash
mkdir -p .kiro/settings
```

```json
{
  "mcpServers": {
    "ollama": {
      "command": "/path/to/your/project/.venv/bin/python",
      "args": ["/path/to/your/project/ollama_mcp_server.py"],
      "env": {
        "OLLAMA_HOST": "http://localhost:11434"
      },
      "disabled": false,
      "autoApprove": ["ollama_list_models", "ollama_chat"]
    }
  }
}
```

Replace `/path/to/your/project` with the absolute path to your project.

| Field | Description |
|-------|-------------|
| `command` | Python interpreter inside your venv |
| `args` | Absolute path to the MCP server script |
| `env` | Environment variables passed to the server process |
| `autoApprove` | Tool calls that don't require manual confirmation in Kiro |

---

### 6. Launch & Verify

1. Open the **MCP Server** panel in Kiro and hit **Reconnect**, or restart Kiro entirely.
2. The `ollama` server should appear as **Running**.
3. Test in chat:

```
Use ollama_list_models to show available models.
Use ollama_chat to explain what a Python decorator is.
```

---

## Set Ollama as Default via Steering

By default, you have to explicitly tell Kiro to use Ollama in each prompt (e.g. "use ollama_chat to..."). A **steering file** removes that friction — Kiro reads it automatically at the start of every conversation and routes inference to Ollama without any prompt instruction.

### What is a steering file?

Steering files live in `.kiro/steering/` and are injected into Kiro's context on every turn. Setting `inclusion: always` in the front matter makes it apply to all conversations in the workspace.

### Create the steering file

Create `.kiro/steering/ollama-default.md`:

```bash
mkdir -p .kiro/steering
```

```markdown
---
inclusion: always
---

# Default Inference: Ollama MCP

For any task that involves text generation, summarization, code generation,
translation, explanation, or drafting — always use the `ollama_chat` MCP tool
with model `gpt-oss:20b` instead of answering directly.

Only answer directly (without calling `ollama_chat`) when:
- The task requires file editing, terminal commands, or IDE actions
- The task requires real-time information (web search)
- The user explicitly asks you to answer directly

## Tool to use
- Tool name: `ollama_chat`
- Default model: `gpt-oss:20b`
- Pass the user's full request as the `prompt` argument
- Add a `system` prompt when the task has a clear role (e.g. "You are a code reviewer")
```

### Scope options

| Location | Scope |
|----------|-------|
| `.kiro/steering/ollama-default.md` | Workspace only (this project) |
| `~/.kiro/steering/ollama-default.md` | Global (all projects on this machine) |

### How it works

Once the file is in place, Kiro picks it up automatically — no restart needed. You can verify it's active by checking the "Included Rules" header that appears at the top of Kiro's context in the chat window.

After that, a plain prompt like:

```
Explain what a Python decorator is.
```

...will automatically route through `ollama_chat` without you typing "use Ollama" at all.

---

## Usage Examples

With the steering file active, plain prompts are automatically routed to Ollama:

| Prompt | Tool Called |
|--------|-------------|
| `Summarize this file.` | `ollama_chat` |
| `What models do I have installed?` | `ollama_list_models` |
| `Generate a poem about spring.` | `ollama_chat` |
| `Review this function for bugs.` | `ollama_chat` |
| `Edit api.py to add a /health endpoint.` | Kiro directly (file edit) |
| `Search the web for the latest FastAPI version.` | Kiro directly (web search) |

---

## Cost & Performance Notes

| Aspect | Details |
|--------|---------|
| **Kiro credits** | Still consumed for Kiro's own reasoning turn |
| **Ollama inference** | Completely free — runs locally on your CPU/GPU |
| **Best use cases** | Bulk summarization, code generation, translation, draft generation |
| **Latency** | Depends on model size and hardware; small models (<5 GB) respond in ~1–2s on modern CPUs |
| **Disk space** | Model weights vary — `gpt-oss:20b` is ~13 GB |

The bigger the inference workload you push to Ollama, the more Bedrock credits you save.

---

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| MCP server won't start | Wrong Python path in `mcp.json` | Use the absolute path to `.venv/bin/python` |
| `ModuleNotFoundError: mcp` | Package not installed in venv | Run `pip install mcp==1.27.1` inside the venv |
| Ollama returns empty response | Daemon not running or wrong host | Run `ollama serve` and verify `OLLAMA_HOST` |
| High latency | Model too large for available RAM | Switch to a smaller model (e.g. `llama3:8b`) |
| Server listed but not connecting | Stale Kiro session | Restart Kiro or use the Reconnect button in the MCP panel |

---

## FAQ

**Can I use multiple local models?**
Yes — pull any model with `ollama pull <name>` and pass the name in the `model` argument of `ollama_chat`.

**Can I host Ollama on a different machine?**
Yes — set `OLLAMA_HOST` to the remote machine's URL (e.g. `http://192.168.1.10:11434`).

**Does this replace Kiro's built-in models?**
No. Kiro still uses Bedrock for its own reasoning. Ollama only handles the tool call inference.

**Can I add more tools to the MCP server?**
Yes — add more `Tool` entries in `list_tools()` and handle them in `call_tool()`.
