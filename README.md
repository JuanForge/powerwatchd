```text
This tool is actively maintained.
Although updates may not be frequent, this is intentional: development prioritizes stability, reliability, and long-term correctness rather than continuous feature addition.
It is personally used to validate its robustness in real usage scenarios.
```

### Make sure to download the releases, not the main branch.

## **An open-source project dedicated to intelligent power management for Linux servers running 24/7.**

It monitors power conditions and UPS status, detects outages and anomalies, and automatically executes scheduled actions to protect services, prevent data corruption, and ensure system continuity.

# Overview

PowerWatchd is a lightweight daemon for **Linux servers (tested on Debian 12)**, designed to protect services during UPS power outages.

It integrates with systemd to gracefully shut down services based on the UPS battery status and service dependencies.

Key Features:
- Specialized UPS management
- Event detection via USB HID (NUT)
- Immediate, graceful service shutdowns

> **Note:** the client relies on `Restart=always` in its systemd unit for
> self-healing (connection loss, keepalive death, exit codes). Without it,
> a failed client stays dead until manual restart.

> Backends other than 2 are likely to be deprecated.

> Service ports must never be exposed to public networks. Always access them through an SSH tunnel.

> Tasks without a defined percentage are assigned a value of 100%.

> > The service must run on the host as root; root privileges are required for beeper access, systemd control, and shutdown operations.

## Features

- UPS event detection
- Execution of **predefined service shutdown sequences**, respecting service dependencies
- Shutdown triggers based on **remaining battery percentage**
- Fully automated, **no CLI or web interface required**
- Runs as a **systemd service**
- **Prometheus integration** support via `--prometheus`

## Backend

| Value | Description |
|-------|-------------|
| 0 | Stable and extensively tested |
| 1 | Under testing: functional but not yet fully stable |
| 2 | Latest experimental version: very fast and resource-efficient |

**Default value:** `2`

# INFO
## Synchronization
When the client runs on the same host as the server, the shutdown threshold must be adjusted to avoid race conditions during coordinated shutdown.
If all components share the same threshold, the master node may terminate before propagating shutdown signals to its clients.

Therefore, the master server should use a lower threshold than its clients (e.g., 20% for the master vs 25% for clients) to guarantee proper shutdown sequencing.

# Python
python3.12.3