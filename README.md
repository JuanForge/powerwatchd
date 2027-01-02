**Intelligent power management for Linux servers running 24/7.**


> [!IMPORTANT]
> 📦 **Always download the [latest release](https://github.com/JuanForge/POWERWATCHD/releases/latest), not the main branch.**


> [!NOTE]
> 🛡️ **Actively maintained.** Infrequent updates are intentional: stability, reliability and long-term correctness first. <br>
> Personally used to validate robustness in real-world scenarios.


> [!WARNING]
> 🔒 **Never expose service ports to public networks**, always access them through an SSH tunnel. <br>
> 🔑 **Run on the host as root** (beeper access, systemd control, shutdown). <br>
> 📊 Tasks without a defined percentage are assigned 100%.


# 📖 Overview


PowerWatchd is a lightweight daemon for **Linux servers (tested on Debian 12)** designed to protect services during UPS power outages.
It monitors power conditions and UPS status, detects outages and anomalies, and automatically executes scheduled actions to protect services, prevent data corruption, and ensure system continuity.

It integrates with systemd to gracefully shut down services based on the UPS battery status and service dependencies.


# 🏗️ Architecture


```mermaid
flowchart TB
    subgraph PWR["⚡ Power"]
        UPS[("🔋 UPS")] --> NUT["NUT<br/>nut-server"]
    end

    SRV["server.py<br/>monitoring & serving"]

    subgraph CL["💻 Clients"]
        CLI["client.py"]
    end

    subgraph ACT["🛠️ Client actions"]
        SVC["systemd services<br/>via D-Bus"]
        KRN["kernel<br/>shutdown"]
    end

    subgraph OUT["📤 Outputs"]
        PROM["Prometheus"]
        NB["notification backends<br/>(Telegram, ...)"]
    end

    NUT -->|UPS metrics| SRV
    SRV <-->|TCP| CLI
    CLI -->|D-Bus| SVC
    CLI -->|shutdown| KRN
    SRV -->|metrics| PROM
    SRV -->|notifications| NB
```



# ✨ Features

- 🔋 Shutdown triggers based on **remaining battery percentage**
- 🤖 Fully automated, no CLI or web interface required
- ⚙️ Runs as a **systemd service**
- 📈 **Prometheus integration** via `--prometheus`
- ✉️ **Telegram notifications** for outage events


# 📋 Requirements

- Python **3.11.2**, **3.12.3**
- [NUT (Network UPS Tools)](https://github.com/networkupstools/nut), already installed, running and **listening on a port**


# 📚 CLI Reference

<details>
<summary><code><strong>server.py</code></strong> — options</summary>

```bash
usage: server.py [-h] [--host HOST] [--port PORT] [--version]
                 [--ups-cache-time SECONDS] [--ups-name UPS_NAME] [--ups-backend {0,1,2}] [--debug] [--prometheus] [--prometheus-port PROMETHEUS_PORT] [--max-clients MAX_CLIENTS] [--ups-backend-host UPS_BACKEND_HOST] [--ups-backend-port UPS_BACKEND_PORT]
                 [--notification-backend {telegram}] [--notification-chat NOTIFICATION_CHAT] [--notification-token NOTIFICATION_TOKEN] [--notification-off-time SECONDS] [--keepalive-timeout SECONDS] [--socket-timeout SECONDS]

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
</details>


<details>
<summary><code><strong>client.py</strong></code> — options</summary>

```bash
usage: client.py [-h] [--host HOST] [--port PORT] [--version] [--no-beep] [--name NAME] [--socket-timeout SECONDS] [--ping-interval SECONDS] [--frame-timeout SECONDS]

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
  --frame-timeout SECONDS
                        Maximum time without a complete frame from the server before considering it dead.

```
</details>

# ⚙️ Deployment (systemd)
## Server
```ini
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
```ini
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


## 🔗 Shutdown Coordination

When the client runs on the **same host** as the server, adjust the shutdown thresholds to avoid race conditions during coordinated shutdown.

If all components share the same threshold, the master node may terminate **before propagating shutdown signals** to its clients.

| Node | Threshold |
|---|---|
| Master server | 20 % |
| Clients | 25 % |

This guarantees proper shutdown sequencing: clients shut down first, the master last.