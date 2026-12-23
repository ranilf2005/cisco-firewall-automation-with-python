# Testing and Validation

Adapted from the dCloud Secure Firewall Automation starter kit.

## Golden rule

Always test in this order:

1. Validation only (`validate_*.py`)
2. Read-only inventory (`get_inventory.py`)
3. Dry run (`create_*.py --dry-run`)
4. Small write test against a **lab or test policy**
5. GUI verification
6. Functional verification (traffic, logs, hit counts)
7. Rollback test

## Verify every use case in three places

1. Script output and the CSV/JSON report in `outputs/reports/` (and `outputs/logs/automation.log`)
2. An API `GET` (a follow-up script such as `get_rules.py`, Postman or FMC API Explorer)
3. The FMC GUI, in the right section

For policy and NAT changes also check the **deployment state** in FMC and the **behavior on the FTD**.

## Per use case

| Use case | Checks |
|---|---|
| Objects (UC 2) | `validate_objects.py` passes → `create_objects.py` → objects visible in **Objects ▸ Object Management ▸ Network** → re-run shows `SKIP` |
| Services (UC 3) | `validate_services.py` → `create_services.py` → protocol and port correct in **Objects ▸ Object Management ▸ Port** |
| Rules (UC 4) | `validate_rules.py` (all zones/objects exist) → `create_rules.py` → rules in the target policy → deploy → generate test traffic, check logs/hit counts |
| NAT (UC 5, optional) | `validate_nat.py` → `create_manual_nat.py --dry-run` → `create_manual_nat.py` → rules under the right NAT policy → deploy → verify translation |
| Compliance (UC 6) | `compliance_report.py` → report exists → spot-check findings in the GUI |

## Rollback (lab)

| Change | Rollback |
|---|---|
| Objects / services | Delete only the newly created test objects |
| Access rules | Delete the newly created test rules, then deploy |
| NAT rules | Delete the newly created NAT rules, then deploy |
| Reports | Nothing to roll back (read-only) |

## Offline tests (no FMC)

```bash
pip install -r python/requirements-dev.txt
ruff check .
pytest -q
```
