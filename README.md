# Secure Firewall Automation with Python: build FMC objects, services and access rules from CSV files

[![CI](https://github.com/ranilf2005/cisco-firewall-automation-with-python/actions/workflows/ci.yml/badge.svg)](https://github.com/ranilf2005/cisco-firewall-automation-with-python/actions/workflows/ci.yml)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Cisco Secure Firewall](https://img.shields.io/badge/Cisco-Secure%20Firewall%20FMC-049fd9?logo=cisco)](https://developer.cisco.com/secure-firewall/)
[![Contributor Covenant](https://img.shields.io/badge/Contributor%20Covenant-2.1-4baaaa.svg)](./CODE_OF_CONDUCT.md)

Python scripts that automate **Cisco Secure Firewall Management Center (FMC)** through its REST API: export the inventory, create network objects, services, access rules and (optionally) manual NAT rules from CSV files, and run a read-only compliance report. The scripts, CSV formats and commands match the **dCloud Secure Firewall Automation starter kit** (`~/secure-firewall-automation-starter`). This is the code for **Lab 2 · Part 1** of the [Secure Firewall Automation dCloud lab](https://ranilf2005.github.io/dcloud_automation/lab2-python/).

> [!WARNING]
> **Lab and learning use only.** These are proof-of-concept scripts for labs, demos and workshops. Do not run them against production firewalls. Adapt, validate and test them for your environment and follow your change-control process.

```mermaid
flowchart LR
  csv[/"inputs/*.csv<br/>your intent"/] --> val["validate_*.py<br/>check the input"]
  val -->|PASSED| create["create_*.py<br/>skip existing, create missing"]
  val -->|FAILED| fix["Fix the CSV"] --> val
  create --> client["common/fmc_client.py<br/>token, paging, retries"]
  client <-->|HTTPS REST API| fmc[("FMC")]
  create --> rep[/"outputs/reports/*_result.csv"/]
  fmc -->|Deploy (manual)| ftd["FTD"]
```

**Status:** `1.1.0` · Beta · for labs, demos and workshops — not production. Built for FMC 7.6 in the Cisco dCloud lab. 19 offline unit tests (no FMC needed).

## Use Case

**Problem.** Building firewall objects and rules by hand in the FMC GUI is slow, easy to get wrong, and hard to repeat or review.

**Solution.** Describe objects, services and rules in CSV files. The scripts validate them, create only what is missing, write a result report, and leave deployment to you.

| Outcome | Manual (GUI) | With these scripts |
|---|---|---|
| Create 4 objects, 3 services, 2 rules, 2 NAT rules | ~11 GUI forms | 4 commands |
| Re-run safety | Duplicates possible | Existing items reported as `SKIP` |
| Bad input | Found after the change | Rejected before anything is sent |
| Audit | Manual review | `compliance_report.csv` |

**Benefits to the organisation**
- Repeatable, reviewable firewall changes stored as data in Git.
- A gentle first step into network automation for firewall teams.

**Challenges solved during development**
- FMC tokens expire after 30 minutes: the client refreshes on HTTP 401 and logs in again if needed.
- FMC rate-limits API calls (about 120 per minute): the client backs off on HTTP 429.
- List endpoints are paged: the client walks every page (up to 1000 items each).
- Rules reference zones, objects and services by ID: the validator resolves names to IDs and stops early if any are missing.

**Ideas that would extend this**
- Automated deployment through `/deployment/deploymentrequests` after review.
- VPN and device onboarding (guided steps in [docs/ADVANCED_USE_CASES.md](./docs/ADVANCED_USE_CASES.md)), object groups, rule placement (sections/categories).
- Excluding more system objects or adding custom checks in the compliance report.

## Installation

### Prerequisites

| Requirement | Notes |
|---|---|
| Cisco Secure Firewall Management Center | 7.x with REST API enabled (dCloud lab: FMC 7.6) |
| FMC API user | Dedicated account with the roles needed to create objects and rules |
| Python | 3.10 or later |
| Network access | HTTPS from your workstation to FMC |

### 1. Clone the repository

```bash
git clone https://github.com/ranilf2005/cisco-firewall-automation-with-python.git
cd cisco-firewall-automation-with-python
```

### 2. Create a virtual environment

```bash
python3 -m venv fw
source fw/bin/activate
```

### 3. Install dependencies

```bash
pip install -r python/requirements.txt
```

### 4. Provide your FMC settings

```bash
cp python/.env.example python/.env
# edit python/.env: FMC_HOST, FMC_USERNAME, FMC_PASSWORD (and VERIFY_SSL=false only for a lab FMC)
```

### 5. Run the read-only check

```bash
python3 python/inventory/get_inventory.py
```

Look for `Authenticated to FMC` and `Inventory export complete`. Then copy the access policy `id` from `outputs/reports/access_policies.json` into `ACCESS_POLICY_ID` in `python/.env`.

## Configuration

All settings live in `python/.env` (git-ignored). Environment variables that are already set win, which suits CI/CD.

| Variable | Default | Purpose |
|---|---|---|
| `FMC_HOST` | — (required) | FMC base URL, must be `https://` |
| `FMC_USERNAME` / `FMC_PASSWORD` | — (required) | API user |
| `FMC_DOMAIN_UUID` | from login token (Global) | Domain all calls are scoped to |
| `VERIFY_SSL` | `true` | Set `false` only for a lab FMC with a self-signed certificate |
| `ACCESS_POLICY_ID` | — | Policy for rules (UC 4) and compliance (UC 6) |
| `NAT_POLICY_ID` | — | NAT policy for the optional UC 5 |
| `OBJECTS_INPUT` / `SERVICES_INPUT` / `RULES_INPUT` / `NAT_INPUT` | `inputs/*.csv` | Default input files |
| `NAMING_PATTERN` | starter policy `^(APP\|NET_\|HOST_\|DB\|DNS)` | Naming policy used by the compliance report |
| `LOG_LEVEL` | `INFO` | Set `DEBUG` for more detail |
| `LOG_TO_FILE` | `true` | Also write `outputs/logs/automation.log` |

### Input files

| File | Columns |
|---|---|
| `inputs/objects.csv` | `name,type,value,description` (`type` = `Host` or `Network`) |
| `inputs/services.csv` | `name,protocol,port,description` (`TCP`/`UDP`, `443` or `8000-8080`) |
| `inputs/rules.csv` | `rule_name,src_zones,dst_zones,src_networks,dst_networks,service_objects,action,enabled,log_begin,log_end,comment` |
| `inputs/nat.csv` | `name,nat_type,source_network,translated_network,destination_interface` (`STATIC`/`DYNAMIC`) |

In `rules.csv`, put several names in one field separated by `;` (for example `inside;dmz`), or leave a field empty for "any". Every name must already exist on FMC. Validation errors use spreadsheet row numbers (the header is row 1).

> **Lab teaching point:** as in the dCloud starter kit, row 2 of `inputs/rules.csv` uses the zone `server`, which does not exist on the lab FMC. `validate_rules.py` reports `Row 2: unknown zone server`; the lab asks you to fix it (use `inside`).

## Usage

Run every command from the repository root with the virtual environment active.

### Scripts

| Use case | Script | Type | What it does |
|---|---|---|---|
| UC 1 | `inventory/get_inventory.py` | Read-only | Exports domains, devices, policies, objects and zones to JSON |
| UC 2 | `objects/validate_objects.py` | Offline | Checks `objects.csv` |
| UC 2 | `objects/create_objects.py` | Write | Creates missing host/network objects |
| UC 3 | `services/validate_services.py` | Offline | Checks `services.csv` |
| UC 3 | `services/create_services.py` | Write | Creates missing protocol-port objects |
| UC 4 | `policy/validate_rules.py` | Read-only | Checks `rules.csv` against the live FMC |
| UC 4 | `policy/create_rules.py` | Write | Adds missing rules to `ACCESS_POLICY_ID` |
| UC 4 | `policy/get_rules.py` | Read-only | Lists the rules in the policy |
| UC 5 (optional) | `nat/validate_nat.py` | Read-only | Checks `nat.csv` against the live FMC |
| UC 5 (optional) | `nat/create_manual_nat.py` | Write | Adds missing manual NAT rules to `NAT_POLICY_ID` |
| UC 6 | `reports/compliance_report.py` | Read-only | Naming, duplicate values, rule logging, rule comments |

### Full run

```bash
python3 python/inventory/get_inventory.py

python3 python/objects/validate_objects.py inputs/objects.csv
python3 python/objects/create_objects.py inputs/objects.csv --dry-run   # plan only
python3 python/objects/create_objects.py inputs/objects.csv

python3 python/services/validate_services.py inputs/services.csv
python3 python/services/create_services.py inputs/services.csv

python3 python/policy/validate_rules.py inputs/rules.csv   # fix row 2 (zone server) first
python3 python/policy/create_rules.py inputs/rules.csv

# Optional UC 5 (set NAT_POLICY_ID first)
python3 python/nat/validate_nat.py inputs/nat.csv
python3 python/nat/create_manual_nat.py inputs/nat.csv --dry-run

# Deploy from the FMC GUI: Deploy > Deployment > select the FTD > Deploy

python3 python/reports/compliance_report.py
column -s, -t < outputs/reports/compliance_report.csv
```

Re-running any create script is safe: existing items are reported as `SKIP`. Every run is also logged to `outputs/logs/automation.log`.

**Rollback (lab):** objects/services — delete the new test objects in FMC; rules and NAT — delete the new rules, then deploy; reports are read-only. See [docs/TESTING.md](./docs/TESTING.md).

### Running the checks

```bash
pip install -r python/requirements-dev.txt
ruff check .
pytest -q
```

## Project structure

```
.github/                CI workflow and issue templates
LICENSES/               License texts (REUSE/SPDX)
docs/
  lab-guide.md          Step-by-step lab (dCloud)
  TESTING.md            Test order, per-use-case checks, rollback
  ADVANCED_USE_CASES.md VPN and device onboarding (guided steps)
  REFERENCES.md         Cisco documentation used
  images/               Screenshots for the guide
inputs/                 objects.csv, services.csv, rules.csv, nat.csv
outputs/reports/        Generated JSON/CSV results (git-ignored)
outputs/logs/           automation.log (git-ignored)
python/
  common/               config, fmc_client, logger, utils
  inventory/ objects/ services/ policy/ nat/ reports/
  .env.example          Settings template (copy to .env)
  requirements.txt, requirements-dev.txt
tests/                  Offline unit tests with a fake FMC
pyproject.toml
AGENTS.md, CHANGELOG.md, CODE_OF_CONDUCT.md, CONTRIBUTING.md,
LICENSE, NOTICE, SECURITY.md
```

## Documentation

- [Lab guide](./docs/lab-guide.md) — the full step-by-step lab with expected output
- [Testing and validation](./docs/TESTING.md) · [Advanced use cases](./docs/ADVANCED_USE_CASES.md) · [References](./docs/REFERENCES.md)
- [Published lab (with screenshots)](https://ranilf2005.github.io/dcloud_automation/lab2-python/)
- [Security](./SECURITY.md) — guardrails and operator responsibilities
- [FMC REST API Quick Start Guide](https://www.cisco.com/c/en/us/support/security/defense-center/products-programming-reference-guides-list.html)

## Related Sandbox

- [Cisco DevNet Sandbox](https://developer.cisco.com/site/sandbox/) — search for "Secure Firewall" / "FMC".
- The lab itself runs in **Cisco dCloud** ("Secure Firewall Automation").
- Companion repos: [Terraform](https://github.com/ranilf2005/cisco-firewall-managing-FMC-objects-with-terraform) (Part 2) and [Ansible](https://github.com/ranilf2005/cisco-firewall-ansible-automation-with-FMC) (Part 3).

## Links to DevNet Learning Labs

- [Cisco Secure Firewall on DevNet](https://developer.cisco.com/secure-firewall/)
- [DevNet Learning Labs](https://developer.cisco.com/learning/)

## Known issues

- Deployment to FTD is manual (by design).
- Rules are added to the policy's default section (no section/category placement).
- Manual NAT payloads differ between FMC releases. UC 5 is optional: confirm the payload in API Explorer and use `--dry-run` first. FMC manual NAT rules have no name, so the CSV name is stored in the rule description.
- The compliance naming check is intentionally simple; tune `NAMING_PATTERN` for your standards.

## Getting help

- Bugs and questions: [GitHub Issues](https://github.com/ranilf2005/cisco-firewall-automation-with-python/issues/new/choose)
- FMC API questions: [Cisco DevNet Community](https://community.cisco.com/t5/devnet/ct-p/devnet)

## Getting involved

Contributions are welcome — see [CONTRIBUTING.md](./CONTRIBUTING.md). All participants are expected to follow the [Code of Conduct](./CODE_OF_CONDUCT.md).

## Credits and references

- **Author:** Ranil Fernando
- Inspired by the [Code Exchange repo template](https://github.com/CiscoDevNet/code-exchange-repo-template)
- Related: [CiscoDevNet/fmc-automation-mcp](https://github.com/CiscoDevNet/fmc-automation-mcp)

## Licensing info

This code is licensed under the Apache License, Version 2.0. See [LICENSE](./LICENSE) and [NOTICE](./NOTICE).

Copyright 2026 Cisco Systems, Inc. and its affiliates.

Third-party packages are installed separately, not redistributed: requests (Apache-2.0), python-dotenv (BSD-3-Clause), urllib3 (MIT); pytest and ruff (MIT) for development.

## Disclaimer

This is an independent community project. It is **not** an official Cisco product, is **not** supported by Cisco TAC, and comes with no Cisco warranty. It is intended for lab, demo and enablement use. Review [SECURITY.md](./SECURITY.md) before running it against any FMC.

Cisco, Cisco Secure Firewall, Firewall Management Center, Firepower Threat Defense and Cisco dCloud are trademarks or registered trademarks of Cisco Systems, Inc.
