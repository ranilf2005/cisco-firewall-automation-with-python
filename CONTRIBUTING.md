# Contributing

Thanks for helping improve this project. Bug reports, documentation fixes and new use cases are all welcome.

## Ground rules

- Follow the [Code of Conduct](./CODE_OF_CONDUCT.md).
- Never include passwords, tokens, customer data, real hostnames or production IP addresses in issues, commits or screenshots.
- Read [SECURITY.md](./SECURITY.md) before changing anything that writes to FMC.

## Rules for changes

1. Every script that writes to FMC must **validate input first**, **skip items that already exist**, support `--dry-run`, and write a result report to `outputs/reports/`.
2. Never log passwords or tokens. Raise `FMCError` with a clear message instead of printing raw responses.
3. Do not deploy to FTD automatically. Deployment stays a separate, explicit step.
4. Keep pure logic (validation, payload building, checks) in functions that the offline tests in `tests/` can call with the fake client.
5. Run `ruff check .` and `pytest -q` before opening a pull request.

## Workflow

1. Fork the repository and create a branch: `git checkout -b feature/my-change`
2. Make your change and run the checks listed in the README ("Running the checks").
3. Test against a **lab** FMC (CML, a virtual lab or a test appliance) — never production.
4. Update `CHANGELOG.md` and the docs, then open a pull request describing what you changed and how you tested it.

By contributing, you agree that your contributions are licensed under the [Apache License 2.0](./LICENSE).
