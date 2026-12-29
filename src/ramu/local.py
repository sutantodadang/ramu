"""Local model adapters. No proxy, redirect or remote endpoint by default."""
from dataclasses import dataclass
import ipaddress
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from ramu.enhance import RamuError

MAX_RESPONSE = 2_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

@dataclass(frozen=True)
class Config:
    provider: str = "ollama"
    model: str = "qwen2.5-coder:3b"
    url: str = "http://127.0.0.1:11434"
    timeout: float = 120

    @classmethod
    def from_env(cls):
        provider = os.getenv("RAMU_PROVIDER", "ollama")
        default_url = "http://127.0.0.1:11434" if provider == "ollama" else "http://127.0.0.1:1234/v1"
        try:
            timeout = float(os.getenv("RAMU_TIMEOUT", "120"))
        except ValueError:
            raise RamuError("RAMU_TIMEOUT must be a number.") from None
        return cls(provider, os.getenv("RAMU_MODEL", "qwen2.5-coder:3b"), os.getenv("RAMU_URL", default_url), timeout)

    def endpoint(self) -> str:
        if self.provider not in ("ollama", "openai"):
            raise RamuError("Provider must be ollama or openai.")
        if not self.model.strip() or not 0 < self.timeout <= 1800:
            raise RamuError("Set a model and a timeout between 0 and 1800 seconds.")
        try:
            u = urllib.parse.urlsplit(self.url)
            port = u.port
            local = ipaddress.ip_address(u.hostname or "").is_loopback
        except ValueError:
            local = False
        if not local or u.scheme not in ("http", "https") or u.username or u.password or u.query or u.fragment:
            raise RamuError("RAMU_URL must be an HTTP(S) literal loopback address (127.0.0.1 or [::1]) without credentials, query or fragment.")
        if self.provider == "ollama" and ("cloud" in self.model.lower()):
            raise RamuError("Cloud model names are not allowed with the Ollama adapter.")
        suffix = "/api/chat" if self.provider == "ollama" else "/chat/completions"
        return self.url.rstrip("/") + suffix

class LocalModel:
    def __init__(self, config: Config):
        self.config = config
        self.endpoint = config.endpoint()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def complete(self, system: str, user: str) -> str:
        payload = {
            "model": self.config.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "stream": False,
        }
        if self.config.provider == "ollama":
            payload["options"] = {"temperature": 0.2, "num_predict": 2048}
        else:
            payload.update(temperature=0.2, max_tokens=2048)
        request = urllib.request.Request(self.endpoint, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
        try:
            with self.opener.open(request, timeout=self.config.timeout) as response:
                raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise RamuError("Local model response exceeded size limit.")
            data = json.loads(raw)
            if self.config.provider == "ollama":
                if data.get("done_reason") == "length":
                    raise RamuError("Model output was truncated. Shorten the input.")
                result = data["message"]["content"]
            else:
                choice = data["choices"][0]
                if choice.get("finish_reason") == "length":
                    raise RamuError("Model output was truncated. Shorten the input.")
                result = choice["message"]["content"]
            if not isinstance(result, str):
                raise ValueError("invalid content")
            return result
        except urllib.error.HTTPError as exc:
            exc.close()
            raise RamuError(f"Local model HTTP {exc.code}. Check server, model name and provider.") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise RamuError("Local model unavailable. Start your local inference server and check RAMU_URL.") from None
        except (ValueError, KeyError, IndexError, AttributeError, TypeError):
            raise RamuError("Unexpected response from local model.") from None
