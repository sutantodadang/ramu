# Integrations

Ramu does not replace an agent's internal prompt, policy or model. Use its wrapper before starting an agent, or request its MCP tool during a session.

- Codex CLI: [CLI reference](https://developers.openai.com/codex/cli/reference/) and [MCP documentation](https://developers.openai.com/codex/mcp/).
- Claude Code: [CLI reference](https://code.claude.com/docs/en/cli-reference) and [MCP documentation](https://code.claude.com/docs/en/mcp).
- Ollama: [API documentation](https://docs.ollama.com/api/).
- Other agents: use the custom argv template or the MCP configuration supported by their client.

For MCP clients that cannot find the executable on PATH, specify the absolute installed path. Environment variables for the local model must be set in the MCP server process environment. On Windows, native executable launches are preferred; use WSL for agents distributed only as batch wrappers.

The tool itself never launches an agent or writes project files. All CLI execution preserves the current working directory and inherits process environment and terminal streams. Do not use a shell interpreter as the custom command if its argument would interpret the generated prompt as code.

In MCP, ask the agent to show the enhanced prompt and wait for your approval. This is a client-side workflow, not an enforcement guarantee. Use the CLI wrapper for an enforced pre-launch approval gate.
