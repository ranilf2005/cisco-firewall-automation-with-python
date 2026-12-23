# Changelog

All notable changes to this project are documented here. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow [Semantic Versioning](https://semver.org/).

## [1.0.0] – 2026-12-23

### Added
- FMC REST client with token refresh, paging and rate-limit retry (`python/common/`).
- UC 1 inventory export; UC 2 objects; UC 3 services; UC 4 access rules (validated against FMC); UC 6 compliance report.
- `--dry-run` on every create script; idempotent create (existing items are skipped).
- Sample inputs in `inputs/`, offline unit tests, CI workflow.
- Lab guide (`docs/lab-guide.md`) for the dCloud Secure Firewall Automation lab, Part 1.
- Compliance files: LICENSE, NOTICE, SECURITY, CONTRIBUTING, CODE_OF_CONDUCT, AGENTS.md, issue templates.
