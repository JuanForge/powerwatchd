import socket
import traceback
from typing import Any

import src.ups.types
from src.ups import errors


class session:
    def __init__(self, ups_name: str, host: str = "127.0.0.1", port: int = 3493, timeout: float = 1.5):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        
        self.ups_name = ups_name
        
        self.payload = f"LIST VAR {self.ups_name}\n".encode("utf-8")  # noqa: UP012
        
        self.payloadEnd = f"END LIST VAR {self.ups_name}".encode("utf-8")  # noqa: UP012
    
    def _decoder(self, data: str):
        d = {}
        for line in data.splitlines():
            if line.startswith("VAR "):               # VAR {ups.name} driver.version.usb "libusb-1.0.26 (API: 0x1000109)"
                parts = line.split(" ", 3) # ["VAR", "{ups.name}", "driver.version.usb", "..."]
                d[parts[2]] = parts[3].strip('"')     # value, parts[3][1:-1] = |2 = driver.version.usb, 3 = "libusb-1.0.26, 1:-1 = (API: 0x1000109)"|
        return d
    
    def _status(self) -> dict[Any, Any]:
        "raise with errors.BackendDeadError"
        buffer = b""
        try:
            self.sock.sendall(self.payload)
            
            while True:
                chunk = self.sock.recv(2048)
                buffer += chunk
                
                if self.payloadEnd in buffer:
                    return self._decoder(
                        buffer.decode()
                            .removeprefix(f"BEGIN LIST VAR {self.ups_name}")
                                .removesuffix(f"END LIST VAR {self.ups_name}")
                    )
                
                elif chunk == b"":
                    raise errors.BackendDeadError("The UPS closed the connection.")
        
        except errors.BackendDeadError: raise
        except Exception:  # noqa: BLE001
            raise errors.BackendDeadError(traceback.format_exc())
    
    def status(self) -> src.ups.types.Status:
        _raw = self._status()
        
        return src.ups.types.Status(
            status="OB" not in _raw["ups.status"],
            battery_charge=int(float(_raw["battery.charge"])),
            raw=_raw
        )
    
    def close(self):
        self.sock.close()