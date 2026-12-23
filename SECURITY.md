# Security

This project automates changes to Cisco Secure Firewall Management Center (FMC). It is built for **labs, demos and workshops**. Read this before pointing it at any FMC.

## Built-in guardrails

| Guardrail | How |
|---|---|
| Validate before change | Every create script validates its CSV first; rules are also checked against the live FMC. |
| Idempotent | Existing objects, services and rules (same name) are skipped, never duplicated. |
| Dry run | `--dry-run` on every create script shows the plan and changes nothing. |
| No automatic deployment | Scripts only save configuration on FMC; you deploy to the FTD yourself. |
| Read-only reports | Inventory and compliance scripts only read from FMC. |
| TLS verified by default | `VERIFY_SSL` defaults to `true`; turning it off logs a warning. |
| No secrets in Git | Credentials live in `python/.env` (git-ignored) or environment variables; CI fails if `python/.env` is committed. |
| No secrets in logs | Passwords and tokens are never logged or included in error messages. |

## Operator responsibilities

- Use a **dedicated FMC API user** with only the roles it needs, separate from GUI accounts.
- Keep credentials out of Git. Use the provided example files and the `.gitignore`; in production use a secrets manager, CI/CD secrets or a vault.
- **Certificate verification is on by default.** Turn it off only for lab FMCs with self-signed certificates.
- Run against a lab FMC first. Review the output and the pending changes in FMC before deploying to any FTD.
- Sanitize logs and screenshots (hostnames, IP addresses, IDs, usernames) before sharing.

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Use GitHub's private vulnerability reporting ("Security" tab → "Report a vulnerability") on this repository. For vulnerabilities in Cisco products themselves, contact the Cisco PSIRT: <https://sec.cloudapps.cisco.com/security/center/resources/security_vulnerability_policy.html>.
