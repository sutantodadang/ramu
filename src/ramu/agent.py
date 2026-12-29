"""Explicit argv-based integrations; never interpret model output as shell code."""
from ramu.enhance import RamuError

PRESETS = {
    "codex": ["codex", "--", "{prompt}"],
    "claude": ["claude", "--", "{prompt}"],
}

def command_for(agent: str | None, custom: list[str], prompt: str) -> list[str]:
    if agent and custom:
        raise RamuError("Choose an agent preset or a custom command, not both.")
    template = PRESETS.get(agent) if agent else custom
    if not template or not template[0] or template[0] == "{prompt}" or template.count("{prompt}") != 1:
        raise RamuError("Provide --agent codex/claude or a command after -- with exactly one standalone {prompt} argument.")
    return [prompt if arg == "{prompt}" else arg for arg in template]
