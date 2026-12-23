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

# Helper
## Server
```bash
usage: server.py [-h] [--host HOST] [--port PORT] [--version] [--ups-cache-time SECONDS] [--ups-name UPS_NAME] [--ups-backend {0,1,2}] [--debug] [--prometheus]
                 [--prometheus-port PROMETHEUS_PORT] [--max-clients MAX_CLIENTS] [--ups-backend-host UPS_BACKEND_HOST] [--ups-backend-port UPS_BACKEND_PORT]
                 [--notification-backend {telegram}] [--notification-chat NOTIFICATION_CHAT] [--notification-token NOTIFICATION_TOKEN]
                 [--notification-off-time SECONDS] [--keepalive-timeout SECONDS] [--socket-timeout SECONDS]

options:
  -h, --help            show this help message and exit
  --host HOST           Listening address.
  --port PORT           Listening port.
  --version             Display the version and exit.
  --ups-cache-time SECONDS
                        UPS status cache duration.
  --ups-name UPS_NAME   Name of the UPS used by the backend.
  --ups-backend {0,1,2}
                        UPS backend ID.
  --debug               Enable debugging output for the program.
  --prometheus          Expose UPS information in Prometheus format.
  --prometheus-port PROMETHEUS_PORT
                        Prometheus server listening port.
  --max-clients MAX_CLIENTS
                        Maximum number of clients connected to the server.
  --ups-backend-host UPS_BACKEND_HOST
                        Backend IP address to connect to.
  --ups-backend-port UPS_BACKEND_PORT
                        Port of the backend to connect to.
  --notification-backend {telegram}
                        Event Notification Backend.
  --notification-chat NOTIFICATION_CHAT
                        Chat Variable.
  --notification-token NOTIFICATION_TOKEN
                        Token Variable.
  --notification-off-time SECONDS
                        Time interval between notifications when the UPS is offline.
  --keepalive-timeout SECONDS
                        Consider a client dead if no data is received within this time.
  --socket-timeout SECONDS
                        Timeout set on the client socket (avoid changing this value).
```


# Client
```bash
usage: client.py [-h] [--host HOST] [--port PORT] [--version] [--no-beep] [--name NAME] [--socket-timeout SECONDS] [--ping-interval SECONDS]

options:
  -h, --help            show this help message and exit
  --host HOST           Server address.
  --port PORT           Server port.
  --version             Display the version and exit.
  --no-beep             Disable the beep sound.
  --name NAME           Client name displayed on server side.
  --socket-timeout SECONDS
                        Timeout set on the socket (avoid changing this value).
  --ping-interval SECONDS
                        Time between ping transmissions. Also controls the UPS information polling interval.
```

# Service - systemd
## Server
```bash
[Unit]
Description=UPS
After=multi-user.target
Wants=multi-user.target

[Service]
WorkingDirectory=/root/powerwatchd
SyslogIdentifier=ups-server
ExecStart=/root/powerwatchd/.venv/bin/python -u /root/powerwatchd/server.py \
    --prometheus \
    --notification-backend telegram \
    --notification-chat "X" \
    --notification-token "X"
Restart=always
RestartSec=5s
KillSignal=SIGINT

[Install]
WantedBy=multi-user.target
```


## Client
```bash
[Unit]
Description=UPS
After=multi-user.target
Wants=multi-user.target

[Service]
WorkingDirectory=/root/powerwatchd
SyslogIdentifier=ups
ExecStart=/root/powerwatchd/.venv/bin/python -u /root/powerwatchd/client.py --name server
Restart=always
RestartSec=5s
KillSignal=SIGINT

[Install]
WantedBy=multi-user.target
```

# INFO
## Synchronization
When the client runs on the same host as the server, the shutdown threshold must be adjusted to avoid race conditions during coordinated shutdown.
If all components share the same threshold, the master node may terminate before propagating shutdown signals to its clients.

Therefore, the master server should use a lower threshold than its clients (e.g., 20% for the master vs 25% for clients) to guarantee proper shutdown sequencing.

# Python
python3.12.3