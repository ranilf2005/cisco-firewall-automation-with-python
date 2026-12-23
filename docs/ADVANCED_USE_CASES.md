# Advanced Use Cases (guided, not coded)

From the dCloud Secure Firewall Automation starter kit. These vary more between FMC releases and designs, so they are documented as guided steps rather than scripts. Do them in a **lab first**.

## VPN automation

1. Build a known-good site-to-site VPN manually in FMC.
2. Inspect the related objects in FMC API Explorer.
3. Identify the fields that vary per site: peer IP, local networks, remote networks, tunnel name.
4. Store those values in CSV or JSON.
5. Write a small script (reuse `python/common/fmc_client.py`) for the exact VPN endpoint and payload of your FMC version.
6. Validate in the GUI, check deployment state, tunnel establishment and encrypted-traffic counters.

## Device onboarding

1. Register one lab FTD manually in FMC.
2. Record each field and assignment step.
3. Identify reusable assignments: device group, access policy, NAT policy, health policy.
4. Build a JSON file with device-specific parameters.
5. Capture the exact endpoint and payload for your FMC version in API Explorer.
6. Automate registration and assignment in a lab only, with validation and `--dry-run` first.

## Deployment

FMC exposes `/deployment/deployabledevices` and `/deployment/deploymentrequests`. Payloads differ between versions; confirm them in API Explorer and keep deployment a separate, explicitly approved step.
