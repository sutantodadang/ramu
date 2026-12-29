# Architecture

Ramu uses a functional core and imperative shell:

- `enhance.py`: immutable request, profile composition, model interface, orchestration.
- `local.py`: loopback-only HTTP model adapters and configuration.
- `agent.py`: pure argument-vector construction and presets.
- `cli.py`: user input, preview, approval, and process launch.
- `editor.py`: external-editor adapter; preview approval and atomic draft file update.
- `terminal.py`: shared terminal-safe preview formatting.
- `mcp.py`: JSON-RPC stdio transport for a single enhancement tool.

The enhancer depends on a model protocol, not an HTTP implementation. Tests inject fake models and mock HTTP endpoints. The CLI owns the only process launch boundary. Agent output is never evaluated as shell code. The MCP transport never executes agents.

Design trade-offs: local inference quality is model-dependent; no output semantic guarantee. No automatic repository scanning, project edits, hooks, history, or cloud fallback. The MCP implementation is intentionally limited to initialize, ping and tool discovery/invocation. Integrations should be verified against installed client versions.
