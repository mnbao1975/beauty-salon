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