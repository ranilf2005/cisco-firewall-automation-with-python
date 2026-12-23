# AGENTS.md

Guidance for AI coding assistants working in this repository.

## What this repo is
Python scripts that automate Cisco Secure Firewall Management Center (FMC) through its REST API, with a step-by-step lab guide (Part 1 of a Python / Terraform / Ansible series).

## Layout
- `python/common/` – shared code: `config.py` (settings from `python/.env`), `fmc_client.py` (auth, refresh, paging, 429 retry), `logger.py`, `utils.py`.
- `python/<use case>/` – one script per action; each has a `main()` and pure helper functions.
- `inputs/*.csv` – intent files. `outputs/reports/` – generated results (git-ignored).
- `tests/` – offline tests with a fake FMC (`tests/conftest.py`).
- `docs/lab-guide.md` – the step-by-step lab; keep it in sync with the code.

## Rules
- Never add credentials, tokens or real customer data. `python/.env` is git-ignored.
- Write scripts: validate → skip existing → `--dry-run` support → result CSV. No automatic deployment.
- Keep `VERIFY_SSL` defaulting to true.
- Run `ruff check .` and `pytest -q`; update README, the lab guide and CHANGELOG.md with behavior changes.
