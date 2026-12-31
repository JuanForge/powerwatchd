import argparse
import os
import selectors
import socket
import sys
import threading
import time
import traceback

import src.protocol.network
import src.ups.errors
import src.ups.types
from src import prometheus
from src.notification.client import main as notification_client
from src.protocol import client as nt_client
from src.protocol import types_nt as types
from src.ups import client as ups_client
from version import __version__


class UPS:
    def __init__(
        self,
        cacheTime: float,
        backend: ups_client.session,
        debug: bool = False
    ) -> None:
        self.lock = threading.Lock()
        self.cache = {}
        self.timelifecache: float = cacheTime
        self.debug = debug
        
        self.backend = backend
    
    def setTimeLifeCache(self, x: float):
        with self.lock:
            self.timelifecache = x
    
    def status(self) -> src.ups.types.Status:
        with self.lock:
            if self.cache.get("time", 0) < time.monotonic() - self.timelifecache:
                start_time = time.monotonic()
                
                self.cache["data"] = self.backend.status()
                if self.cache["data"] == None:
                    raise RuntimeError("UPS data stale ( 53 )")
                
                if self.debug:
                    print(f"time for status ups : {time.monotonic() - start_time}")
                self.cache["time"] = time.monotonic()
            
            return self.cache["data"]

def client(
    sock: socket.socket,
    addr: tuple[str, int]|tuple[str, int, int, int],
    metrics: prometheus.session,
    ups: UPS,
    notification: notification_client,
    exit: threading.Event,
    socket_timeout: float,
    keepalive_timeout: float,
    event_update: socket.socket # read a bytes for Event
) -> None:
    start_time_connect = time.monotonic()
    
    name: str|None = None
    shutdown: str|None = None
    try:
        sock.settimeout(socket_timeout)
        
        session = nt_client.server(sock)
        
        start_time_ping = time.monotonic()
        
        data = session._session.recv()
        if data["type"] != "handshake_name":
            raise ConnectionError("Expected handshake message")
        
        name = str(data['name'] or "unknown")
        shutdown = str(data.get("shutdown", "unknown"))
        
        notification.send_msg(f"login: {name}")
        
        session._session.send({"type": "handshake_ack"})
        
        
        sock.setblocking(False)
        selector = selectors.DefaultSelector()
        selector.register(sock, selectors.EVENT_READ, "client")
        selector.register(event_update, selectors.EVENT_READ, "event")
        
        while True:
            metrics.addclient(name=name, shutdown=shutdown, ip=addr[0], time=int(time.monotonic() - start_time_connect))
            try:
                data = None
                
                selector_value = selector.select(socket_timeout)
                if not selector_value:
                    raise TimeoutError()
                
                for key, _ in selector_value:
                    if key.data == "client":
                        data = session.recv()
                    
                    elif key.data == "event":
                        event_update.recv(1)
                        print("recv event !")
                        # force send a update of the UPS, called by main loop
                        continue
                    
                    else:
                        raise KeyError("104")
                
                
                if isinstance(data, types.ping):
                    start_time_ping = time.monotonic()
                    session.pong()
                
                data_ups = ups.status()
                
                session.UPS(
                    status=data_ups.status,
                    battery_charge=data_ups.battery_charge
                )
                
                
                notification.send(data_ups.battery_charge, data_ups.status)
                
                pkts, _bytes = session._session.take_sent_delta()
                metrics.sent_pkts(
                    pkts
                )
                metrics.sent_bytes(
                    _bytes
                )
                
                pkts, _bytes = session._session.take_recv_delta()
                metrics.recv_pkts(
                    pkts
                )
                metrics.recv_bytes(
                    _bytes
                )
                
            except (TimeoutError, BlockingIOError):
                if time.monotonic() - start_time_ping > keepalive_timeout:
                    sys.stderr.write("client: keepalive timeout\n")
                    return
    except src.ups.errors.BackendDeadError as e:
        sys.stderr.write(f"{type(e).__module__}.{type(e).__qualname__}: {e}\n")
        exit.set()
    
    except (
        src.protocol.network.errors.PeerClosed,
        src.protocol.network.errors.SendIncomplete
    ) as e:
        sys.stderr.write(f"{type(e).__module__}.{type(e).__qualname__}: {e}\n")
    
    finally:
        if name and shutdown:
            notification.send_msg(f"logout: {name}")
            metrics.removeclient(name=name, shutdown=shutdown, ip=addr[0])
        
        try: sock.close()
        except Exception: pass  # noqa: BLE001, S110

def prometheus_thread(metrics: prometheus.session, host: str, port: int, ups: UPS):
    conn = False
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((host, port))
        sock.listen(20)
        
        print(f"Prometheus listen: {host}:{port}")
        while True:
            try:
                conn = sock.accept()[0]
                conn.settimeout(5)
                
                data = b""
                while b"\r\n\r\n" not in data and len(data) < ( 1024 * 1024 * 4):
                    chunk = conn.recv(1024)
                    if not chunk:
                        break
                    data += chunk
                else:
                    # pyrefly: ignore[bad-argument-type]
                    metrics.update(ups.status().raw)
                    conn.sendall(metrics._dumps())
            except Exception:  # noqa: BLE001
                print(traceback.format_exc())
            finally:
                if conn:
                    conn.close()
    except BaseException:  # noqa: BLE001
        print(traceback.format_exc())
        os._exit(197)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        allow_abbrev=False
    )
    
    parser.add_argument(
        "--host",
        help="Listening address.",
        type=str,
        default="127.0.0.1"
    )
    
    parser.add_argument(
        "--port",
        help="Listening port.",
        type=int,
        default=2152
    )
    
    parser.add_argument(
        "--version",
        action="store_true",
        help="Display the version and exit."
    )
    
    parser.add_argument(
        "--ups-cache-time",
        help="UPS status cache duration.",
        metavar="SECONDS",
        type=int,
        default=1,
    )
    
    parser.add_argument(
        "--ups-name",
        help="Name of the UPS used by the backend.",
        default="ecoEaton"
    )
    
    parser.add_argument(
        "--ups-backend",
        type=str,
        help="UPS backend ID.",
        choices=["0", "1", "2"],
        default="2"
    )
    
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debugging output for the program."
    )
    
    parser.add_argument(
        "--prometheus",
        action="store_true",
        help="Expose UPS information in Prometheus format."
    )
    
    parser.add_argument(
        "--prometheus-port",
        help="Prometheus server listening port.",
        type=int,
        default=2162
    )
    
    parser.add_argument(
        "--max-clients",
        type=int,
        help="Maximum number of clients connected to the server.",
        default=32
    )
    
    parser.add_argument(
        "--ups-backend-host",
        type=str,
        help="Backend IP address to connect to.",
        default="127.0.0.1"
    )
    
    parser.add_argument(
        "--ups-backend-port",
        type=int,
        help="Port of the backend to connect to.",
        default=3493
    )
    
    parser.add_argument(
        "--notification-backend",
        choices=["telegram"],
        default=None,
        help="Event Notification Backend."
    )
    
    parser.add_argument(
        "--notification-chat",
        type=str,
        default=None,
        help="Chat Variable."
    )
    
    parser.add_argument(
        "--notification-token",
        type=str,
        default=None,
        help="Token Variable."
    )
    
    parser.add_argument(
        "--notification-off-time",
        type=int,
        default=240,
        help="Time interval between notifications when the UPS is offline.",
        metavar="SECONDS"
    )
    
    parser.add_argument(
        "--keepalive-timeout",
        type=float,
        default=10.0,
        metavar="SECONDS",
        help="Consider a client dead if no data is received within this time."
    )
    
    parser.add_argument(
        "--socket-timeout",
        type=float,
        default=1.0,
        metavar="SECONDS",
        help="Timeout set on the client socket (avoid changing this value)."
    )
    
    args = parser.parse_args()
    
    if args.version:
        print(f"version : {__version__}")
        sys.exit(0)
    
    notification = notification_client(
        backend=args.notification_backend,
        token=args.notification_token,
        chat=args.notification_chat,
        time_off=args.notification_off_time
    )
    notification.send(100, True, "Server started", True)
    
    metrics = prometheus.session()
    
    clients: list[
        tuple[
            threading.Thread,
            tuple[
                socket.socket, # main loop ( write )
                socket.socket  # thread    ( read )
            ]
        ]
    ] = []
    
    exit = threading.Event()
    
    
    ups = UPS(
        cacheTime=args.ups_cache_time,
        backend=ups_client.session(
            backend=args.ups_backend,
            host=args.ups_backend_host,
            port=args.ups_backend_port,
            name=args.ups_name
        ),
        debug=args.debug
    )
    
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((args.host, args.port))
    sock.listen(args.max_clients)
    
    sock.settimeout(1)
    
    print(f"Server listen: {args.host}:{args.port}")
    
    
    if args.prometheus:
        threading.Thread(
            target=prometheus_thread,
            args=(
                metrics,
                args.host,
                args.prometheus_port,
                ups
            ),
            daemon=True
        ).start()
    
    old_ups_status: bool|None = None
    
    while not exit.is_set():
        # signale de changement toutes les <settimeout>s
        try:
            
            try:
                conn, addr = sock.accept()
            except TimeoutError:
                conn, addr = None, None
            
            ups_status = ups.status()
            
            if not old_ups_status is ups_status.status:
                print("send event !")
                for _ in clients:
                    try:
                        _[1][0].sendall(b"\x01")
                    except BlockingIOError:
                        continue
            
            old_ups_status = ups_status.status
            
            for thread, Event in clients.copy():
                if not thread.is_alive():
                    thread.join()
                    clients.remove((thread, Event))
            
            if conn and addr:
                if args.max_clients is None or len(clients) < args.max_clients:
                    
                    Event = socket.socketpair()
                    Event[0].setblocking(False)
                    Event[1].setblocking(False)
                    
                    thread = threading.Thread(
                        target=client,
                        args=(
                            conn,
                            addr,
                            metrics,
                            ups,
                            notification,
                            exit,
                            args.socket_timeout,
                            args.keepalive_timeout,
                            Event[1]
                        ),
                        daemon=True
                    )
                    
                    thread.start()
                    
                    clients.append(
                        (
                            thread,
                            Event
                        )
                    )
                    
                    
                    last_ok = time.monotonic()
                else:
                    try: conn.close()
                    except: pass  # noqa: E722, S110
        except (ConnectionResetError, ConnectionAbortedError) as e: # for BSD
            sys.stderr.write(str(e)+"\n")
        
        except KeyboardInterrupt:
            print("KeyboardInterrupt !")
            sys.exit(0)