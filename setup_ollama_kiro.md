# Setting Up Ollama MCP Server in Kiro

Build a custom Python MCP server that exposes local Ollama models to Kiro, letting you harness free local inference while still using Kiro's Bedrock-powered reasoning.

> **TL;DR**
> 1. Install Ollama & pull models (`gemma4:e4b` for general tasks, `qwen3.5:9b-nvfp4` for code).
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
             │ (ollama_chat / ollama_code)
┌────────────▼──────────┐
│  ollama_mcp_server.py │
│  (Python MCP Server)  │
└────────────┬──────────┘
             │ Local HTTP
┌────────────▼──────────┐
│        Ollama         │
│  (Local LLM runtime)  │
│  • gemma4:e4b (chat)  │
│  • qwen3.5:9b (code)  │
└───────────────────────┘
```

1. You ask Kiro something.
2. Kiro decides to delegate the inference to a local model based on the steering rules.
3. Kiro invokes `ollama_code` (for code tasks) or `ollama_chat` (for general text tasks).
4. The MCP server forwards the prompt to the appropriate local Ollama model.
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

Pull the required models:

```bash
# General text tasks (summarization, translation, explanation)
ollama pull gemma4:e4b

# Code tasks (generation, review, debugging, refactoring)
ollama pull qwen3.5:9b-nvfp4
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
```

**Tools exposed:**

| Tool | Model | Purpose |
|------|-------|---------|
| `ollama_chat` | `gemma4:e4b` (default, overridable) | General text: summarization, translation, explanation, drafting |
| `ollama_code` | `qwen3.5:9b-nvfp4` (hardcoded) | Code: generation, review, debugging, refactoring, tests |
| `ollama_list_models` | — | List locally available Ollama models |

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
      "autoApprove": ["ollama_list_models", "ollama_chat", "ollama_code"]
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

1. Open the **MCP Server** panel in Kiro (sidebar → Kiro icon → MCP Servers section) and hit **Reconnect**, or restart Kiro entirely.
2. The `ollama` server should appear as **Running**.
3. Test in chat:

```
Use ollama_list_models to show available models.
How do I reverse a list in Python?
What is the capital of France?
```

The first question routes through `ollama_code` (code task), the second through `ollama_chat` (general knowledge).

---

## Set Ollama as Default via Steering

By default, you'd have to explicitly tell Kiro to use Ollama in each prompt. A **steering file** removes that friction — Kiro reads it automatically and routes inference to the appropriate Ollama tool without any prompt instruction.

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

## Code tasks → `ollama_code`

For any task that involves code — including code generation, code review, code validation,
refactoring, debugging, explaining code, or writing tests — always use the `ollama_code` MCP tool.

- Tool name: `ollama_code`
- Model: `qwen3.5:9b-nvfp4` (fixed, no model parameter needed)
- Pass the user's full request as the `prompt` argument
- Add a `system` prompt when the task has a clear role (e.g. "You are an expert Python developer")

## General text tasks → `ollama_chat`

For any other task that involves text generation, summarization, translation, explanation,
or drafting — use the `ollama_chat` MCP tool with model `gemma4:e4b`.

- Tool name: `ollama_chat`
- Default model: `gemma4:e4b`
- Pass the user's full request as the `prompt` argument
- Add a `system` prompt when the task has a clear role (e.g. "You are a code reviewer")

## Answer directly (no Ollama tool) when:
- The task requires file editing, terminal commands, or IDE actions
- The task requires real-time information (web search)
- The user explicitly asks you to answer directly
```

### Routing summary

| Task Type | Tool | Model | Example |
|-----------|------|-------|---------|
| Code generation | `ollama_code` | `qwen3.5:9b-nvfp4` | "Write a FastAPI endpoint for user login" |
| Code review | `ollama_code` | `qwen3.5:9b-nvfp4` | "Review this function for bugs" |
| Debugging | `ollama_code` | `qwen3.5:9b-nvfp4` | "Why does this throw a TypeError?" |
| Summarization | `ollama_chat` | `gemma4:e4b` | "Summarize this document" |
| Translation | `ollama_chat` | `gemma4:e4b` | "Translate this to Vietnamese" |
| General knowledge | `ollama_chat` | `gemma4:e4b` | "What is the capital of Canada?" |
| File editing | Kiro directly | — | "Add a /health endpoint to api.py" |
| Web search | Kiro directly | — | "What's the latest FastAPI version?" |

### Scope options

| Location | Scope |
|----------|-------|
| `.kiro/steering/ollama-default.md` | Workspace only (this project) |
| `~/.kiro/steering/ollama-default.md` | Global (all projects on this machine) |

### How it works

Once the file is in place, Kiro picks it up automatically — no restart needed. You can verify it's active by checking the "Included Rules" header that appears at the top of Kiro's context in the chat window.

After that, plain prompts are automatically routed:

```
How do I reverse a list in Python?     → ollama_code (qwen3.5:9b-nvfp4)
What is the capital of Canada?         → ollama_chat (gemma4:e4b)
```

---

## Usage Examples

With the steering file active, plain prompts are automatically routed:

| Prompt | Tool Called | Model |
|--------|-------------|-------|
| `Write a Python decorator for caching.` | `ollama_code` | `qwen3.5:9b-nvfp4` |
| `Review this function for bugs.` | `ollama_code` | `qwen3.5:9b-nvfp4` |
| `Explain what a Python decorator is.` | `ollama_code` | `qwen3.5:9b-nvfp4` |
| `Summarize this file.` | `ollama_chat` | `gemma4:e4b` |
| `What models do I have installed?` | `ollama_list_models` | — |
| `Generate a poem about spring.` | `ollama_chat` | `gemma4:e4b` |
| `Translate this to French.` | `ollama_chat` | `gemma4:e4b` |
| `Edit api.py to add a /health endpoint.` | Kiro directly | — |
| `Search the web for the latest FastAPI version.` | Kiro directly | — |

---

## Cost & Performance Notes

| Aspect | Details |
|--------|---------|
| **Kiro credits** | Still consumed for Kiro's own reasoning turn |
| **Ollama inference** | Completely free — runs locally on your CPU/GPU |
| **Best use cases** | Code generation, bulk summarization, translation, draft generation |
| **Latency** | Depends on model size and hardware; both models respond in ~1–3s on Apple Silicon |
| **Disk space** | `gemma4:e4b` ~5 GB, `qwen3.5:9b-nvfp4` ~6 GB |

The bigger the inference workload you push to Ollama, the more Bedrock credits you save.

---

## Troubleshooting

| Symptom | Likely Cause | Fix |
|---------|--------------|-----|
| MCP server won't start | Wrong Python path in `mcp.json` | Use the absolute path to `.venv/bin/python` |
| `ModuleNotFoundError: mcp` | Package not installed in venv | Run `pip install mcp==1.27.1` inside the venv |
| `ModuleNotFoundError: ollama` | Package not installed in venv | Run `pip install ollama==0.6.2` inside the venv |
| Ollama returns empty response | Daemon not running or wrong host | Run `ollama serve` and verify `OLLAMA_HOST` |
| Model not found error | Model not pulled | Run `ollama pull gemma4:e4b` or `ollama pull qwen3.5:9b-nvfp4` |
| High latency | Model too large for available RAM | Check with `ollama list` and consider smaller models |
| Server listed but not connecting | Stale Kiro session | Use the Reconnect button in the MCP panel or restart Kiro |
| Steering not taking effect | File not in correct location | Ensure it's at `.kiro/steering/ollama-default.md` with `inclusion: always` front matter |

---

## FAQ

**Can I use multiple local models?**
Yes — pull any model with `ollama pull <name>` and pass the name in the `model` argument of `ollama_chat`. The `ollama_code` tool uses a fixed model (`qwen3.5:9b-nvfp4`).

**Can I host Ollama on a different machine?**
Yes — set `OLLAMA_HOST` to the remote machine's URL (e.g. `http://192.168.1.10:11434`).

**Does this replace Kiro's built-in models?**
No. Kiro still uses Bedrock for its own reasoning. Ollama only handles the tool call inference.

**Can I add more tools to the MCP server?**
Yes — add more `Tool` entries in `list_tools()` and handle them in `call_tool()`.

**Why two separate tools instead of one?**
Different models excel at different tasks. `qwen3.5:9b-nvfp4` is optimized for code understanding and generation, while `gemma4:e4b` handles general text tasks better. Separating them lets the steering file route automatically.

**How do I change the code model?**
Edit the hardcoded model name in `ollama_mcp_server.py` in the `ollama_code` handler, then restart the MCP server.
