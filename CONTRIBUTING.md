# Contributing

1. Fork, then `git checkout -b feat/short-name`.
2. `pip install -r requirements-dev.txt`
3. Make the change and add tests. A new rule needs boundary tests and a fictional scenario.
4. Run `ruff check .`, `pytest -q`, `bandit -q -r src scripts`.
5. Open a pull request describing what changed, why, and any false-positive impact.

Use Conventional Commits. Never commit secrets, databases or real user data. Offensive features against third-party systems will not be accepted.
