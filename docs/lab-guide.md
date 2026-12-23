# Lab Guide — Secure Firewall Automation with Python (FMC REST API)

Lab 2 · Part 1 of the Cisco dCloud **Secure Firewall Automation** lab. The published version with screenshots is at <https://ranilf2005.github.io/dcloud_automation/lab2-python/>.

**Time:** about 60 minutes · **Level:** beginner friendly

You will:

1. **Read** the firewall inventory (domains, devices, policies, objects, zones).
2. **Validate and create** network objects from a CSV file.
3. **Validate and create** service (port) objects from a CSV file.
4. **Validate and create** access control rules from a CSV file.
5. **Deploy** the policy from FMC to the firewall (FTD).
6. **Audit** the configuration with a read-only compliance report.

> Part 1 also produces the **domain UUID** and **access policy ID** used in Part 2 ([Terraform](https://github.com/ranilf2005/cisco-firewall-managing-FMC-objects-with-terraform)) and Part 3 ([Ansible](https://github.com/ranilf2005/cisco-firewall-ansible-automation-with-FMC)).

---

## How the automation works

Every script follows the same pattern: you describe **what you want** in a CSV file; the script **validates** it, **authenticates** to FMC, **creates only what is missing**, and **writes a result report**. The FTD receives the change only when you **deploy** it.

Key ideas:

- **REST API** — everything in the FMC GUI is also an HTTPS endpoint, such as `/api/fmc_config/v1/domain/{domainUUID}/object/networks`.
- **Authentication token** — the script logs in once (`/api/fmc_platform/v1/auth/generatetoken`) and sends the token with every request. Tokens last 30 minutes; the client refreshes them automatically.
- **Domain UUID** — almost every call is scoped to a domain. The lab has one: **Global**.
- **Idempotency** — running a create script twice never creates duplicates; the second run reports **SKIP**.
- **Validation before change** — bad input is rejected before anything touches the firewall.

---

## Lab environment

| Host | IP address | Role |
|------|-----------|------|
| **Ubuntu 26.04 (Code Server & GitLab)** | `198.18.1.18` | **Your workstation.** Run every step from here. |
| FMC 7.6 (`fmcv764`) | `198.18.1.10` | Firewall Management Center used by this lab |
| FMC (`fmcv100`) | `198.18.1.11` | Second FMC/FTD pair (not used in the guided steps) |
| Ubuntu2604-LAN | `198.18.2.10` | Inside host |
| Cisco CML | `198.18.1.2` | Cisco Modeling Labs |

Networks: inside `198.18.2.0/24` → outside `198.18.1.0/24`. **Credentials** for every system are shown in your dCloud session details and in the published lab guide; they are deliberately not stored in this repository.

---

## Step 1 — Connect to your workstation

1. In the dCloud topology, open **ubuntu2604 (Code Server & GitLab)** ▸ **Remote Access** ▸ **VM Console** (or connect with Cisco Secure Client VPN).
2. Open **code-server** at `https://198.18.1.18:8080` and the **FMC GUI** at `https://198.18.1.10`.
3. Both use self-signed certificates in the lab, so the browser shows **Not secure**. Click **Advanced ▸ Proceed**.

If FMC says your account is already logged in, click **End Existing Session** (one GUI session per user).

---

## Step 2 — Get the project and prepare Python

In the dCloud lab the project is pre-installed in `~/secure-firewall-automation-starter`. On your own machine, clone this repository instead:

```bash
git clone https://github.com/ranilf2005/cisco-firewall-automation-with-python.git
cd cisco-firewall-automation-with-python
```

Create and activate the virtual environment, then install the packages:

```bash
python3 -m venv fw
source fw/bin/activate          # prompt now starts with (fw)
pip install -r python/requirements.txt
```

> **Always activate the venv first.** In every new terminal run `source fw/bin/activate` from the project root. Without it, scripts fail with `ModuleNotFoundError: requests`.

Create your settings file:

```bash
cp python/.env.example python/.env
```

Edit `python/.env` and set `FMC_HOST=https://198.18.1.10`, `FMC_USERNAME`, `FMC_PASSWORD` and — because the lab FMC uses a self-signed certificate — `VERIFY_SSL=false`.

> The scripts add `python/` to the import path themselves, so `export PYTHONPATH=$PWD/python` is optional. It is still needed for `python3 -c "import common.fmc_client"` style checks.

---

## Step 3 — USE CASE 1: Inventory and visibility (read-only)

```bash
python3 python/inventory/get_inventory.py
```

| Log line | Meaning |
|----------|---------|
| `INFO common.fmc_client Authenticated to FMC` | Login worked and a token was received |
| `WARNING ... VERIFY_SSL=false: certificate checks are OFF` | Expected in the lab only |
| `INFO __main__ Inventory export complete. Files written to outputs/reports` | **USE CASE 1 passed** |

Check the files and note the IDs you need later:

```bash
ls -l outputs/reports
python3 -m json.tool outputs/reports/domains.json | less          # Global domain uuid
python3 -m json.tool outputs/reports/access_policies.json | less  # access policy id
python3 -m json.tool outputs/reports/security_zones.json | less   # zone names (inside, outside)
```

Compare them with the FMC GUI (**Devices ▸ Device Management**, **Objects ▸ Object Management**, **Policies ▸ Access Control**).

Now update `python/.env`:

```ini
FMC_DOMAIN_UUID=<uuid from domains.json>        # e.g. e276abec-e0f2-11e3-8169-6d9ed49b625f
ACCESS_POLICY_ID=<id from access_policies.json>
```

> `e276abec-e0f2-11e3-8169-6d9ed49b625f` is FMC's built-in **Global** domain UUID, identical on every FMC.

---

## Step 4 — USE CASE 2: Validate and create network objects

`inputs/objects.csv`:

| name | type | value |
|------|------|-------|
| `APP1_HOST` | Host | `10.10.10.10` |
| `APP1_NET` | Network | `10.10.20.0/24` |
| `DB1_HOST` | Host | `10.10.30.10` |
| `DNS1` | Host | `192.168.1.53` |

```bash
python3 python/objects/validate_objects.py inputs/objects.csv     # offline check
python3 python/objects/create_objects.py inputs/objects.csv --dry-run
python3 python/objects/create_objects.py inputs/objects.csv
column -s, -t < outputs/reports/objects_result.csv
```

Expected: all four objects show **CREATED**. Confirm them in **Objects ▸ Object Management ▸ Network**.

**Idempotency test** — run the create command again. Every row now shows **SKIP — Object already exists**.

> Why does validation still pass after the objects exist? `validate_objects.py` checks only the CSV file (columns, IP/subnet format, duplicate names in the file). It never contacts FMC.

---

## Step 5 — USE CASE 3: Validate and create services

```bash
python3 python/services/validate_services.py inputs/services.csv
python3 python/services/create_services.py inputs/services.csv
column -s, -t < outputs/reports/services_result.csv
```

Expected: `DNS_UDP` → `UDP/53`, `HTTPS_TCP` → `TCP/443`, `MYSQL_TCP` → `TCP/3306`, all **CREATED**. Check **Objects ▸ Object Management ▸ Port**. A second run shows **SKIP**.

---

## Step 6 — USE CASE 4: Validate and create access rules

Before you start: `ACCESS_POLICY_ID` must be set, and every zone, network and service in `inputs/rules.csv` must exist on FMC.

```bash
cat inputs/rules.csv
python3 python/policy/validate_rules.py inputs/rules.csv
```

This validator **logs in to FMC** and resolves every name. If it fails with, for example, `Validation FAILED — Row 2: unknown zone server`, row 2 uses a zone FMC does not have. Compare with `outputs/reports/security_zones.json` (the lab has `inside` and `outside`), fix the CSV and re-run.

```bash
python3 python/policy/create_rules.py inputs/rules.csv
column -s, -t < outputs/reports/rules_result.csv
```

Expected:

```text
rule_name      status   detail
ALLOW_APP1_DB  CREATED  Access rule created
ALLOW_DNS      CREATED  Access rule created
```

A second run shows `SKIP  Rule already exists`. In **Policies ▸ Access Control**, open your policy and check each rule's zones, networks, service, action, **logging** and **comment**.

| Rule | Action | Source zone → network | Destination zone → network | Service |
|------|--------|-----------------------|----------------------------|---------|
| `ALLOW_APP1_DB` | Allow | `inside` → `APP1_HOST` | `inside` → `DB1_HOST` | `MYSQL_TCP` |
| `ALLOW_DNS` | Allow | `inside` → `APP1_NET` | `outside` → `DNS1` | `DNS_UDP` |

---

## Step 7 — Deploy the policy to the firewall

FMC stores the configuration, but the FTD enforces only what is **deployed**. The scripts never deploy automatically.

1. In the FMC GUI click **Deploy ▸ Deployment**.
2. Select your FTD and click **Deploy**.
3. Wait for **SUCCESS**.

> Extension idea: FMC's deployment API (`/deployment/deployabledevices`, `/deployment/deploymentrequests`) can do this from a pipeline after review.

---

## Step 8 — USE CASE 6: Compliance and audit report (read-only)

```bash
python3 python/reports/compliance_report.py
column -s, -t < outputs/reports/compliance_report.csv
```

| Finding | What it means |
|---------|---------------|
| `NAMING` | Name does not match `NAMING_PATTERN` (for example a lower-case, misspelled `gatway_198.18.1.1`) |
| `DUPLICATE_VALUE` | Another object already has the same IP/subnet |
| `RULE_LOGGING` | Rule does not log at end of connection (`logEnd`) |
| `RULE_COMMENT` | Rule has no comment explaining why it exists |

System-defined objects such as `any-ipv4` are skipped by default. Add `--include-system` to check them too. A compliance check is only as good as the rules you code — tune `NAMING_PATTERN` for your standards.

---

## What you achieved

| Use case | What it proved |
|----------|----------------|
| UC 1 Inventory | API login works; you can read anything from FMC |
| UC 2 Objects | CSV → validated → created, idempotently |
| UC 3 Services | Protocol-port objects from code |
| UC 4 Rules | Validation against live FMC, then rule creation |
| Deploy | Configuration pushed to the FTD |
| UC 6 Compliance | Read-only audit reporting |

**Next:** do the same kind of work declaratively in [Part 2 — Terraform](https://github.com/ranilf2005/cisco-firewall-managing-FMC-objects-with-terraform).

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `ModuleNotFoundError: requests` / `dotenv` | Virtual environment not active | `source fw/bin/activate` |
| `Missing settings: FMC_HOST ...` | `python/.env` not created or empty | `cp python/.env.example python/.env` and fill it in |
| `Authentication failed (HTTP 401)` | Wrong host or credentials | Check `FMC_HOST`, `FMC_USERNAME`, `FMC_PASSWORD` |
| SSL / certificate error | Lab FMC uses a self-signed certificate | Set `VERIFY_SSL=false` (lab only) |
| `Validation FAILED — Row N: unknown zone …` | Zone in `rules.csv` does not exist | Use names from `security_zones.json` |
| `ACCESS_POLICY_ID is not set` / `not found` | Missing or wrong policy ID | Copy the `id` from `access_policies.json` |
| `FMC rate limit reached; retrying` | More than ~120 calls per minute | Nothing to do; the client waits and retries |
| Rules exist on FMC but traffic is unchanged | Not deployed | Step 7 |
