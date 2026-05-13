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