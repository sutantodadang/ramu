# Security policy

This is an early-stage project. Only the latest version is supported.

Please report security vulnerabilities privately via GitHub Security Advisories (if enabled), rather than publicly disclosing exploit details or private prompts in issues.

Ramu restricts inference traffic to loopback endpoints, disables proxies and redirects, and does not store prompts. A local endpoint can still forward data elsewhere; only connect to inference servers you trust. Enhanced text is untrusted: review before sending. Your downstream agent remains responsible for its own sandbox and permissions.

Agent launches use argv, not a shell, and require approval by default. Do not supply shell interpreters as custom commands. Do not include secrets in prompts or context files.
