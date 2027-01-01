import argparse
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from pydbus import SystemBus

import src.protocol.network
from src import buzzer, systemd
from src import config_client as config
from src.protocol import client as nt_client
from src.protocol import types_nt as types
from version import __version__


def keepalive(
    session: nt_client.client,
    keepalive_exit: threading.Event,
    ping_interval: float
) -> None:
    try:
        while True:
            session.ping()
            time.sleep(ping_interval)
    except:  # noqa: E722
        formatted = [
            f"[KEEP ALIVE]: {line}"
            for line in traceback.format_exc().splitlines()
        ]
        sys.stderr.write("\n".join(formatted) + "\n")
    finally:
        keepalive_exit.set()

def AntiBoucle(tasks: list[config.StopTask]):
    seen = set()
    
    def visit(task_name: str, path: list[str]):
        if task_name in path:
            print(f"Loop detected : {' -> '.join(path + [task_name])}")
            return False
        if task_name in seen:
            return True
        seen.add(task_name)
        task = next((t for t in tasks if t.name == task_name), None)
        if not task:
            return True
        for dep in task.dependency:
            result = visit(dep, path + [task_name])
            if result is False:
                return False
        return True
    
    for task in tasks:
        result = visit(task.name, [])
        if result is False:
            return False
    
    return True

def audio(STOP: threading.Event, buzzer_s: buzzer.load):
    while not STOP.wait(8):
        buzzer_s.beep(2000, 500)

def _flush(x: str = ""):
    if x: print(x)
    sys.stdout.flush()
    sys.stderr.flush()

def shutdown():
    # // time.sleep(2)
    _flush("shutdown via SystemBus")
    try:
        login1 = SystemBus().get(".login1")
        login1.PowerOff(False)
    except Exception:  # noqa: BLE001
        print(traceback.format_exc())
        _flush("shutdown via systemctl")
        try:
            subprocess.run(["systemctl", "poweroff"], timeout=10, check=True)
        except Exception:  # noqa: BLE001
            print(traceback.format_exc())
            _flush("shutdown via sysrq-trigger")
            os.system("sync; echo o > /proc/sysrq-trigger")
    finally:
        os._exit(74)


class main:
    def __init__(self, JSON: config.Config, beep: None|buzzer.load):
        self.JSON = JSON
        self.bus = SystemBus()
        self.threadbeep: None|threading.Thread = None
        self.threadbeepSTOP = threading.Event()
        self.oldstatus: bool = True
        self.beep = beep
        self.tasks = JSON.OnBattery.StopTask
        
        self.task_table: list[config.StopTask] = []  # service_table
        self.task_stopped: list[config.StopTask] = []
    
    def update(self, status: bool, charge: int) -> None:
        if status == False:
            print("Battery-powered server.")
            
            if self.oldstatus == True: # first battery
                if self.beep:
                    self.threadbeep = threading.Thread(
                        target=audio,
                        args=(self.threadbeepSTOP, buzzer_s),
                        daemon=True
                    )
                    self.threadbeep.start()
                
                for task in self.tasks:
                    _status = systemd.status(
                        task.name, bus=self.bus
                    )
                    
                    if isinstance(_status, dict):
                        _status_status = _status['status']
                        print(f"[STATUS]: [{task.name}]: '{_status_status}'")
                        
                        if _status_status in ('active',):
                            self.task_table.append(
                                task
                            )
            
            if charge <= self.JSON.OnBattery.shutdown.percent:
                print("SHUTDOWN !")
                shutdown()
            
            for task in self.task_table:
                if task in self.task_stopped:
                    continue
                
                task_shutdown: bool = True
                
                for deb in self.tasks:
                    if task.name in deb.dependency:
                        status_deb = systemd.status(
                            deb.name,
                            bus=self.bus
                        )
                        
                        if isinstance(status_deb, dict):
                            status_deb = status_deb['status']
                            
                            if not status_deb in ('inactive', 'failed', 'deactivating'):
                                print(f"[WARNING]: '{task.name}' ask by '{deb.name}' ('{status_deb}') and possibly others.")
                                task_shutdown = False
                                break
                
                if task_shutdown and (charge <= task.percent):
                    print(f"[STOP]: {task.name}")
                    systemd.service.stop(
                        task.name,
                        bus=self.bus,
                        lock=False
                    )
                    self.task_stopped.append(task)
        
        elif status == True:  # noqa: SIM102
            if self.oldstatus == False: # first return to sector
                print("Server on mains power.")
                
                if self.threadbeep:
                    self.threadbeepSTOP.set()
                    self.threadbeep.join()
                    self.threadbeep = None
                    self.threadbeepSTOP.clear()
                
                index = {}
                for t in self.task_stopped:
                    index[t.name] = t
                
                def __load__(task: str) -> None:
                    current = index.get(task)
                    
                    if current is None:
                        print(f"[WARNING]: Unknown task: '{task}'")
                        return
                    
                    for dep in current.dependency:
                        __load__(dep)
                    
                    print(f"[START]: {task}")
                    
                    systemd.service.start(
                        task,
                        bus=self.bus,
                        lock=False
                    )
                
                for task in self.task_stopped:
                    __load__(task.name)
                
                self.task_stopped = []
                self.task_table = []
        
        self.oldstatus = status

if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    
    parser = argparse.ArgumentParser(
        allow_abbrev=False
    )
    
    parser.add_argument(
        "--host",
        help="Server address.",
        type=str,
        default="127.0.0.1"
    )
    
    parser.add_argument(
        "--port",
        help="Server port.",
        type=int,
        default=2152
    )
    
    parser.add_argument(
        "--version",
        action="store_true",
        help="Display the version and exit."
    )
    
    parser.add_argument(
        "--no-beep",
        action="store_true",
        default=False,
        help="Disable the beep sound."
    )
    
    parser.add_argument(
        "--name",
        type=str,
        help="Client name displayed on server side."
    )
    
    parser.add_argument(
        "--socket-timeout",
        type=float,
        default=1.0,
        metavar="SECONDS",
        help="Timeout set on the socket (avoid changing this value)."
    )
    
    parser.add_argument(
        "--ping-interval",
        type=float,
        default=4.0,
        metavar="SECONDS",
        help="Time between ping transmissions. Also controls the UPS information polling interval."
    )
    
    parser.add_argument(
        "--frame-timeout",
        type=float,
        default=10.0,
        metavar="SECONDS",
        help="Maximum time without a complete frame from the server before considering it dead."
    )
    
    args = parser.parse_args()
    
    if args.version:
        print(f"version : {__version__}")
        sys.exit(0)
    
    buzzer_s = None
    if (not args.no_beep):
        buzzer_s = buzzer.load()
        buzzer_s.beep(2000, 500)
    
    name = args.name
    
    with open('config.client.json', 'r') as file:
        JSON = config.Config.model_validate_json(file.read())
    
    if not AntiBoucle(JSON.OnBattery.StopTask):
        sys.exit(157)
    
    
    app = main(JSON, beep=buzzer_s)
    sock = None
    try:
        i = 0
        while i != (JSON.offlineServer.retry or 1):
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(JSON.offlineServer.tcpTimeoutSec)
                
                print(f"Connect (try: {i+1})...")
                
                sock.connect((args.host, args.port))
                
                session = nt_client.client(sock)
                
                print(f"name client : {name}")
                
                session.handshake(name, shutdown=JSON.OnBattery.shutdown.percent)
                
                d = session.recv()
                
                if isinstance(d, types.handshake_ack):
                    print("Connect : OK")
                    break
                else:
                    raise ConnectionError(f"Handshake failed: {d}")
            except Exception as e:  # noqa: BLE001
                print(str(e))
                i += 1
                if buzzer_s: buzzer_s.beep(3000, 500)
                time.sleep(JSON.offlineServer.retryIntervalSec)
        else:
            if JSON.offlineServer.shutdown == True:
                shutdown()
                sys.exit(178)
            else:
                sys.exit(180)
        
        session._sock.settimeout(args.socket_timeout)
        
        keepalive_exit = threading.Event()
        
        keepalive_thread = threading.Thread(
            target=keepalive,
            args=(
                session,
                keepalive_exit,
                args.ping_interval
            ),
            daemon=True
        )
        keepalive_thread.start()
        
        last_frame = time.monotonic()
        
        while not keepalive_exit.is_set():
            try:
                data = session.recv()
                last_frame = time.monotonic()
                
                if isinstance(data, types.UPS):
                    app.update(data.status, data.battery_charge)
                
                elif isinstance(data, types.pong):
                    pass
                
            except TimeoutError:
                if time.monotonic() - last_frame > args.frame_timeout:
                    raise RuntimeError("no complete frame within the allotted time")
        
        raise RuntimeError("keepalive thread is dead")
    
    except src.protocol.network.errors.PeerClosed as e:
        sys.stderr.write(f"{type(e).__module__}.{type(e).__qualname__}: {e}\n")
        sys.exit(288)
    except KeyboardInterrupt:
        print("KeyboardInterrupt !")
        sys.exit(0)