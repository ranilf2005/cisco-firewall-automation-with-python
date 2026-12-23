# Changelog

All notable changes to this project are documented here. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org/).

## [1.2.0] – 2026-12-23

### Changed
- Repository is fully self-contained: the lab guide, README and docs reference only files in this repository (no external lab site, no starter-kit folder needed).
- Removed lab-environment specifics (lab IP addresses, host names, access steps and default credentials). Settings templates now hold `<...>` placeholders that you replace with your own FMC address and API credentials.
- Placeholders that are left unchanged are detected and reported with a clear message before anything contacts FMC.
- Certificate verification is on in every example; turn it off only for a lab FMC with a self-signed certificate.

## [1.1.0] – 2026-12-23

### Changed
- Aligned with the original lab starter kit: `rules.csv` columns (`rule_name,src_zones,dst_zones,src_networks,dst_networks,service_objects,action,enabled,log_begin,log_end,comment`), several names per field separated by `;`, spreadsheet row numbers in errors (header = row 1), starter error wording, `FAILED` status, compliance report column `type`, starter naming policy as the default.
- Sample inputs replaced with the starter's files, including the deliberate `server` zone on row 2 of `rules.csv` used by the lab.
- Logs are also written to `outputs/logs/automation.log`.

### Added
- Optional USE CASE 5: `nat/validate_nat.py` and `nat/create_manual_nat.py` with `inputs/nat.csv` and `NAT_POLICY_ID` (validated against FMC, idempotent by description, `--dry-run`).
- `docs/TESTING.md`, `docs/ADVANCED_USE_CASES.md`, `docs/REFERENCES.md`.
- Tests for the new formats and NAT (19 offline tests).

### Removed
- The uploaded starter-kit folder: merged into the main code (it contained compiled `__pycache__` files, no licence headers and code for the other two repos).

## [1.0.0] – 2026-12-23

### Added
- FMC REST client with token refresh, paging and rate-limit retry (`python/common/`).
- UC 1 inventory export; UC 2 objects; UC 3 services; UC 4 access rules (validated against FMC); UC 6 compliance report.
- `--dry-run` on every create script; idempotent create (existing items are skipped).
- Sample inputs in `inputs/`, offline unit tests, CI workflow.
- Lab guide (`docs/lab-guide.md`), Part 1 of the series.
- Compliance files: LICENSE, NOTICE, SECURITY, CONTRIBUTING, CODE_OF_CONDUCT, AGENTS.md, issue templates.
