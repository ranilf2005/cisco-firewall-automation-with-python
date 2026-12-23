# Lab Guide — Secure Firewall Automation with Python (FMC REST API)

Part 1 of a three-part series. Everything you need is in this repository: the scripts in [`python/`](../python), the sample inputs in [`inputs/`](../inputs) and the settings template [`python/.env.example`](../python/.env.example).

**Time:** about 60 minutes · **Level:** beginner friendly

You will:

1. **Read** the firewall inventory (domains, devices, policies, objects, zones).
2. **Validate and create** network objects from a CSV file.
3. **Validate and create** service (port) objects from a CSV file.
4. **Validate and create** access control rules from a CSV file.
5. *(Optional)* **Validate and create** manual NAT rules from a CSV file.
6. **Deploy** the policy from FMC to the firewall (FTD).
7. **Audit** the configuration with a read-only compliance report.

> Part 1 also produces the **domain UUID** and **access policy ID** used in Part 2 ([Terraform](https://github.com/ranilf2005/cisco-firewall-managing-FMC-objects-with-terraform)) and Part 3 ([Ansible](https://github.com/ranilf2005/cisco-firewall-ansible-automation-with-FMC)).

> **Use a lab FMC.** Never run this against production. You provide your own FMC address and credentials — nothing is pre-filled.

---

## What you need

| Item | Notes |
|------|-------|
| A lab **FMC** (7.x) managing at least one **FTD** | Any lab: Cisco Modeling Labs, a virtual lab, or a test appliance |
| An FMC **API user** | A dedicated account allowed to read and create objects and rules |
| Two **security zones** on the FTD | The samples use `inside` and `outside` |
| A workstation with **Python 3.10+** and HTTPS access to FMC | Linux, macOS or Windows |

You will need these values from your environment — **have them ready, they are not in this repository**:

| Value | Where to find it |
|-------|------------------|
| FMC address | Your FMC's URL, e.g. `https://<your-fmc>` |
| FMC API username and password | Your FMC administrator |
| Domain UUID | Step 3 (`domains.json`) |
| Access policy ID | Step 3 (`access_policies.json`) |
| NAT policy ID (optional) | FMC **Devices ▸ NAT**, or API Explorer |

---

## How the automation works

Every script follows the same pattern: you describe **what you want** in a CSV file; the script **validates** it, **authenticates** to FMC, **creates only what is missing**, and **writes a result report** to `outputs/reports/`. The FTD receives the change only when you **deploy** it.

```mermaid
flowchart LR
  csv[/"inputs/*.csv"/] --> val["validate_*.py"]
  val -->|PASSED| create["create_*.py"]
  val -->|FAILED| fix["Fix the CSV"] --> val
  create --> client["python/common/fmc_client.py"]
  client <-->|HTTPS REST API| fmc[("FMC")]
  create --> rep[/"outputs/reports/*_result.csv"/]
  fmc -->|Deploy| ftd["FTD"]
```

Key ideas:

- **REST API** — everything in the FMC GUI is also an HTTPS endpoint, such as `/api/fmc_config/v1/domain/{domainUUID}/object/networks`.
- **Authentication token** — the client logs in once (`/api/fmc_platform/v1/auth/generatetoken`) and refreshes the token automatically.
- **Domain UUID** — almost every call is scoped to a domain, usually **Global**.
- **Idempotency** — running a create script twice never creates duplicates; the second run reports **SKIP**.
- **Validation before change** — bad input is rejected before anything touches the firewall.

### Repository layout

```text
python/
├── common/        config.py, fmc_client.py, logger.py, utils.py
├── inventory/     get_inventory.py                       (UC 1)
├── objects/       validate_objects.py, create_objects.py (UC 2)
├── services/      validate_services.py, create_services.py (UC 3)
├── policy/        validate_rules.py, create_rules.py, get_rules.py (UC 4)
├── nat/           validate_nat.py, create_manual_nat.py  (UC 5, optional)
├── reports/       compliance_report.py                   (UC 6)
├── .env.example   settings template
└── requirements.txt
inputs/            objects.csv, services.csv, rules.csv, nat.csv
outputs/reports/   results (created when you run the scripts)
outputs/logs/      automation.log
```

---

## Step 1 — Get the project

```bash
git clone https://github.com/ranilf2005/cisco-firewall-automation-with-python.git
cd cisco-firewall-automation-with-python
```

Run **every** command in this guide from this folder (the repository root).

---

## Step 2 — Prepare Python and your settings

```bash
python3 -m venv fw
source fw/bin/activate              # Windows PowerShell: fw\Scripts\Activate.ps1
pip install -r python/requirements.txt
```

> In every new terminal, activate the environment again. Without it, scripts fail with `ModuleNotFoundError: requests`.

Create your settings file from the template and **fill in your own values**:

```bash
cp python/.env.example python/.env      # Windows: Copy-Item python\.env.example python\.env
```

| Setting in `python/.env` | Set it to |
|--------------------------|-----------|
| `FMC_HOST` | Your FMC URL, `https://<your-fmc>` |
| `FMC_USERNAME`, `FMC_PASSWORD` | Your FMC API user |
| `VERIFY_SSL` | `true`; set `false` only if your **lab** FMC uses a self-signed certificate |

`python/.env` is git-ignored, so your credentials never leave your machine. Until these values are set, every script stops with a message telling you what is missing.

---

## Step 3 — USE CASE 1: Inventory and visibility (read-only)

```bash
python3 python/inventory/get_inventory.py
```

| Log line | Meaning |
|----------|---------|
| `INFO common.fmc_client Authenticated to FMC` | Login worked and a token was received |
| `WARNING ... VERIFY_SSL=false: certificate checks are OFF` | Only if you turned certificate checks off |
| `INFO __main__ Inventory export complete. Files written to outputs/reports` | **USE CASE 1 passed** |

Every run is also written to `outputs/logs/automation.log`. Check the files and note the IDs you need later:

```bash
ls -l outputs/reports
python3 -m json.tool outputs/reports/domains.json | less          # Global domain uuid
python3 -m json.tool outputs/reports/access_policies.json | less  # access policy id
python3 -m json.tool outputs/reports/security_zones.json | less   # zone names
```

Compare them with the FMC GUI (**Devices ▸ Device Management**, **Objects ▸ Object Management**, **Policies ▸ Access Control**). Then add to `python/.env`:

```ini
FMC_DOMAIN_UUID=<uuid from domains.json>
ACCESS_POLICY_ID=<id from access_policies.json>
```

> FMC's built-in **Global** domain UUID is `e276abec-e0f2-11e3-8169-6d9ed49b625f` on every FMC.

---

## Step 4 — USE CASE 2: Validate and create network objects

[`inputs/objects.csv`](../inputs/objects.csv):

| name | type | value |
|------|------|-------|
| `APP1_HOST` | Host | `10.10.10.10` |
| `APP1_NET` | Network | `10.10.20.0/24` |
| `DB1_HOST` | Host | `10.10.30.10` |
| `DNS1` | Host | `192.168.1.53` |

Change the values to suit your lab if needed.

```bash
python3 python/objects/validate_objects.py inputs/objects.csv     # offline check
python3 python/objects/create_objects.py inputs/objects.csv --dry-run
python3 python/objects/create_objects.py inputs/objects.csv
column -s, -t < outputs/reports/objects_result.csv
```

Expected: all four objects show **CREATED**. Confirm them in **Objects ▸ Object Management ▸ Network**.

**Idempotency test** — run the create command again: every row shows **SKIP — Object already exists by name**.

> `validate_objects.py` checks only the CSV (columns, IP/subnet format, duplicate names). It never contacts FMC, so it still passes after the objects exist.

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

Before you start: `ACCESS_POLICY_ID` must be set, and every zone, network and service in [`inputs/rules.csv`](../inputs/rules.csv) must exist on FMC.

```bash
cat inputs/rules.csv
```

```text
rule_name,src_zones,dst_zones,src_networks,dst_networks,service_objects,action,enabled,log_begin,log_end,comment
ALLOW_APP1_DB,inside,server,APP1_HOST,DB1_HOST,MYSQL_TCP,ALLOW,true,false,true,Approved CHG12345
ALLOW_DNS,inside,outside,APP1_NET,DNS1,DNS_UDP,ALLOW,true,false,true,Approved CHG12346
```

Put several names in one field with `;` (for example `inside;dmz`), or leave it empty for "any".

```bash
python3 python/policy/validate_rules.py inputs/rules.csv
```

This validator **logs in to FMC** and resolves every name. The sample file contains a deliberate mistake, so the first run fails:

```text
Validation FAILED — Row 2: unknown zone server
```

Row 2 (the header is row 1) uses the zone `server`. Compare with `outputs/reports/security_zones.json`, change `server` to a zone you have (for example `inside`), save and re-run until you see `Validation PASSED`. If your zones have different names, change both rows to match.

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

---

## Step 6b — USE CASE 5 (optional): Manual NAT rules

1. Find your NAT policy ID (**Devices ▸ NAT**, or API Explorer `GET /policy/ftdnatpolicies`) and set `NAT_POLICY_ID` in `python/.env`.
2. Review [`inputs/nat.csv`](../inputs/nat.csv) (`name,nat_type,source_network,translated_network,destination_interface`; `nat_type` is `STATIC` or `DYNAMIC`; `destination_interface` is a security zone such as `outside`).

```bash
python3 python/nat/validate_nat.py inputs/nat.csv
python3 python/nat/create_manual_nat.py inputs/nat.csv --dry-run
python3 python/nat/create_manual_nat.py inputs/nat.csv
column -s, -t < outputs/reports/nat_result.csv
```

FMC manual NAT rules have no name, so the CSV name is stored in the rule **description** and used to skip rules that already exist. Manual NAT payloads can differ between FMC releases — confirm them in API Explorer (`https://<your-fmc>/api/api-explorer`) first.

---

## Step 7 — Deploy the policy to the firewall

FMC stores the configuration, but the FTD enforces only what is **deployed**. The scripts never deploy automatically.

1. In the FMC GUI click **Deploy ▸ Deployment**.
2. Select your FTD and click **Deploy**.
3. Wait for **SUCCESS**.

---

## Step 8 — USE CASE 6: Compliance and audit report (read-only)

```bash
python3 python/reports/compliance_report.py
column -s, -t < outputs/reports/compliance_report.csv
```

The report has three columns: `type`, `name`, `detail`.

| `type` | What it means |
|--------|---------------|
| `NAMING` | Name does not follow the naming policy — by default it must start with `APP`, `NET_`, `HOST_`, `DB` or `DNS` |
| `DUPLICATE_VALUE` | Another object already has the same IP/subnet |
| `RULE_LOGGING` | Rule does not log at end of connection (`logEnd`) |
| `RULE_COMMENT` | Rule has no comment explaining why it exists |

System-defined objects such as `any-ipv4` are skipped by default; add `--include-system` to check them. Set `NAMING_PATTERN` in `python/.env` to your own standard.

---

## What you achieved

| Use case | What it proved |
|----------|----------------|
| UC 1 Inventory | API login works; you can read anything from FMC |
| UC 2 Objects | CSV → validated → created, idempotently |
| UC 3 Services | Protocol-port objects from code |
| UC 4 Rules | Validation against live FMC, then rule creation |
| UC 5 NAT (optional) | Manual NAT rules from code |
| Deploy | Configuration pushed to the FTD |
| UC 6 Compliance | Read-only audit reporting |

More checks and rollback steps: [TESTING.md](./TESTING.md). **Next:** [Part 2 — Terraform](https://github.com/ranilf2005/cisco-firewall-managing-FMC-objects-with-terraform).

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| `ModuleNotFoundError: requests` / `dotenv` | Virtual environment not active | `source fw/bin/activate` |
| `Missing settings: FMC_HOST ...` | `python/.env` not created or not filled in | `cp python/.env.example python/.env` and add your values |
| `FMC_HOST must start with https://` | Address typed without `https://` | Use `https://<your-fmc>` |
| `Authentication failed (HTTP 401)` | Wrong host or credentials | Check `FMC_HOST`, `FMC_USERNAME`, `FMC_PASSWORD` |
| SSL / certificate error | Lab FMC uses a self-signed certificate | Set `VERIFY_SSL=false` (lab only) |
| `Validation FAILED — Row N: unknown zone …` | Zone in `rules.csv` does not exist (row 2 `server` is deliberate) | Use names from `security_zones.json` |
| `ACCESS_POLICY_ID is not set` / `not found` | Missing or wrong policy ID | Copy the `id` from `access_policies.json` |
| `NAT_POLICY_ID is not set` | Optional UC 5 not configured | Set `NAT_POLICY_ID` in `python/.env` |
| `FMC rate limit reached; retrying` | More than ~120 calls per minute | Nothing to do; the client waits and retries |
| Rules exist on FMC but traffic is unchanged | Not deployed | Step 7 |
| FMC GUI says "already logged in" | One GUI session per user | Click **End Existing Session** |
