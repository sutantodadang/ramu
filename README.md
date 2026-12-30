# Ramu

**Better prompts. Your model. Your approval.**

Ramu (Indonesian: *meramu*, to blend or compose) is a local-first prompt enhancer for AI coding agents. It rewrites your draft with a local language model, shows the result, and waits for your approval before launching the agent.

```text
Your draft → Local LLM → Original + enhanced preview → Approve → Coding agent
                                                    └ Cancel → Nothing sent
```

## Why Ramu?

- Use local models through Ollama, LM Studio, llama.cpp server, or another local OpenAI-compatible endpoint.
- Enhance drafts directly inside an existing Codex CLI or Claude Code session using their external-editor shortcut.
- Launch Codex CLI, Claude Code, or a custom command; no shell interpolation of generated prompts.
- Preview original and enhanced prompts before execution. Cancel by default.
- Use the provided MCP tool manually from a running agent, even in an existing session.
- Preserve user intent and language; coding, general, and review profiles.
- Explicit context files only. No automatic source-tree scan, telemetry, or prompt history.

## Quick start

Python 3.10+ and a running local inference server are required. The app has no third-party runtime dependencies.

### Windows portable (no Python installation)

Download `ramu-windows-x64.zip` from [GitHub Releases](https://github.com/sutantodadang/ramu/releases), extract it into a trusted folder and add that folder to the current terminal PATH. For example, if extracted to `C:\Tools\Ramu`:

```powershell
$env:Path = "C:\Tools\Ramu;$env:Path"
ramu --version
$env:VISUAL = "ramu-editor"
$env:EDITOR = "ramu-editor"
codex
```

The binaries are unsigned alpha builds; verify the ZIP against the published SHA256SUMS.txt. A local inference server and the chosen agent must still be installed separately.

### Python package

Install from this repository (not published on PyPI yet):

```sh
pipx install git+https://github.com/sutantodadang/ramu.git
```

Or clone and install:

```sh
git clone https://github.com/sutantodadang/ramu.git
cd ramu
python -m pip install .
```

Install [Ollama](https://ollama.com), download the model once, and start the local runtime:

```sh
ollama pull qwen2.5-coder:3b
ollama serve
```

If Ollama is already running, skip `ollama serve`. Choose another downloaded model with `--model`.

```sh
ramu enhance -p "fix login bug"
ramu run --agent codex -p "fix login bug"
ramu run --agent claude -p "Improve slow database queries"
```

Illustrative output (actual results depend on your model):

```text
Original prompt:
fix login bug

Enhanced prompt (review before sending):
Investigate the login failure. Reproduce it, identify the root cause,
and make the smallest fix consistent with existing architecture.
Add or update regression tests and report the verification results.

Launch agent? [y/N]
```

Press Enter or type `n` to cancel, or `y` to send. No agent is started until approval. To see the result without sending, use `--dry-run`. Explicit `--yes` skips confirmation for automation, but still prints the preview to stderr. Noninteractive execution requires `--yes` or `--dry-run`.

## Integrations

### Interactive enhancement inside an existing agent session

Use Ramu as the agent's external prompt editor. In a terminal where Ramu is installed:

Bash / Zsh:

```sh
export VISUAL=ramu-editor
export EDITOR=ramu-editor
codex
# or claude
```

PowerShell (native Windows):

```powershell
$env:VISUAL = "ramu-editor"
$env:EDITOR = "ramu-editor"
codex
# or claude
```

1. Type a draft normally in the agent composer.
2. Press **Ctrl+G** (external editor).
3. Ramu runs the local model and displays the original and enhanced text.
4. Approve with `y` to replace the draft; Enter or `n` keeps it unchanged.
5. The agent restores the draft to its composer. Review or edit it, then press Enter to submit.

No prompt is automatically sent, and no new agent session is launched. Set the environment variables in the terminal before starting the agent; they override your usual external editor for that shell. The same approach works with any CLI supporting a blocking external editor that receives a draft file and re-reads it when the editor exits. It does not modify arbitrary terminal input or add a native always-visible indicator. Use plain text drafts; attachment placeholders and agent-specific input markup have not been validated.

See [Codex prompt editor](https://learn.chatgpt.com/docs/cli-customization) and [Claude Code interactive mode](https://code.claude.com/docs/en/interactive-mode). Client versions and custom shortcuts may differ.


### Other CLI agents

Supply your own command after `--` with exactly one standalone `{prompt}` argument. Place it where your agent expects prompt input. Use an option terminator if supported to prevent leading-dash prompts from being parsed as options:

```sh
ramu run -p "review my changes" -- codex exec -- '{prompt}'
ramu run -p "review my changes" -- claude -p -- '{prompt}'
```

The executable and options are selected by you, never by the model. On Windows use WSL or a native agent executable; Windows batch wrappers (.cmd/.bat) are intentionally not launched. Agent binaries must be installed and authenticated separately. Ramu does not alter agent permission settings or globally intercept keystrokes.

### MCP (existing agent sessions)

Register the stdio server once:

```sh
codex mcp add ramu -- ramu mcp
claude mcp add --transport stdio ramu -- ramu mcp
```

For other clients, configure a stdio MCP server with command `ramu` and argument `mcp`. The exposed tool is `enhance_prompt(prompt, profile?, context?)`. Ask the agent to enhance a draft and show you the result without acting on it, then approve it separately. **MCP is on-demand, not an automatic interception hook; the MCP client has already received your original message. The CLI wrapper is the path that guarantees your approval before Ramu launches an agent.**

See [integration details](docs/integrations.md).

### Local models

| Variable | Default |
| --- | --- |
| RAMU_PROVIDER | ollama |
| RAMU_MODEL | qwen2.5-coder:3b |
| RAMU_URL | http://127.0.0.1:11434 (Ollama); http://127.0.0.1:1234/v1 (OpenAI-compatible) |
| RAMU_TIMEOUT | 120 seconds |

```sh
ramu enhance --provider openai --url http://127.0.0.1:1234/v1 --model my-loaded-model -p "refactor the service"
ramu enhance --profile review --context-file requirements.md -p "review this implementation" --json
echo "write tests" | ramu enhance
```

Set environment variables for persistent configuration, or use per-command flags. Only literal loopback IP addresses are accepted; HTTP proxies and redirects are disabled. Use a genuinely local model: the app cannot establish whether your inference server itself forwards requests to a cloud service. Agent execution may send approved prompts to your agent's provider.

## Development

```sh
python -m pip install --editable .
python -m unittest discover -s tests -v
python -m compileall -q src tests
```

Tests include mock local HTTP endpoints, MCP messages, argument isolation and preview approval. See [architecture](docs/architecture.md), [contributing](CONTRIBUTING.md), and [security](SECURITY.md).

## License

Apache-2.0.
