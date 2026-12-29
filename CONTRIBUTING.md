# Contributing

Issues, bug reports and pull requests are welcome. Please include reproduction steps, OS, Ramu version and model configuration, but redact prompts or secrets.

1. Fork and clone the repository.
2. Install with `python -m pip install -e .`.
3. Make a small, focused change with tests.
4. Run `python -m unittest discover -s tests -v`.
5. Open a pull request describing the problem, solution and verification.

Keep the functional core independent of IO; inject dependencies through interfaces. Do not add telemetry or remote inference fallbacks. New execution paths must preserve explicit user approval and avoid shell interpolation.
