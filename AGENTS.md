# Instructions for coding agents

- Use Python 3.11 and type hints. Follow the existing naming and formatting conventions. Keep modules small and prefer standard library tools where practical.
- Keep HTTP routing in `api`, settings and logging in `core`, SQLAlchemy lifecycle and sessions in `database`, persistence models in `models`, and request and response contracts in `schemas`.
- Put application workflows in `services`, detection logic in `detection`, and response policy in `response`. Keep the platform independent of protected websites.
- Read credentials from configuration and keep local secrets out of Git. Exclude passwords, authentication tokens, and API keys from logs and error responses. Keep the local server on loopback.
- Preserve working functionality and public contracts unless the module explicitly changes them. Preserve existing environments and user files.
- Add tests for new behavior and relevant failure paths. Use isolated databases and run the full test suite with `python -m pytest -q` from the repository root.
- Implement only the approved module. Update `PROJECT_CONTEXT.md` after each completed module and update `README.md` when setup, commands, or public endpoints change.
