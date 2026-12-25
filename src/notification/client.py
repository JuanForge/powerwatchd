import threading
import time
import traceback
from typing import Literal


class main:
    def __init__(self, backend: Literal["telegram"] | None, token: str, chat: str, time_off: int) -> None:
        if backend is None:
            # pyrefly: ignore[implicit-any-attribute]
            self.backend = None
        
        elif backend == "telegram":
            from src.notification.backends.telegram import main
            self.backend = main(
                chat=chat,
                token=token
            )
        
        else:
            raise ValueError("invalid notification backend")
        
        self.ups_status_lock = threading.RLock()
        self.ups_status_old: bool|None = None
        self.ups_status_false_time = time.monotonic()
        self.time_off = time_off
        self.lock = threading.RLock()
        self.interval = 1.0
        self.prefix = "[notification]:"
    
    def _thread(
        self,
        message: str,
        _interval: float|None = None,
        use_raise: bool = False
    ) -> str|None:
        if not _interval is None:
            interval = _interval
        else:
            interval = self.interval
        
        with self.lock:
            try:
                return self.backend.event(
                    message=message
                ) if self.backend else ""
            except Exception:
                error = (
                    self.backend.error if hasattr(self.backend, "error") else ""
                )
                
                lines = f"{traceback.format_exc()}\n{error}".splitlines()
                formatted = [f"{self.prefix} {line}" for line in lines]
                print("\n".join(formatted))
                if use_raise:
                    raise
            finally:
                time.sleep(interval)
    
    def _send(self, content: str, fork: bool):
        if not self.backend is None:
            if fork:
                threading.Thread(
                    target=self._thread,
                    args=(content,),
                    daemon=True
                ).start()
            else:
                self._thread(content, _interval=0.0, use_raise=True)
    
    def send_msg(self, content: str, fork: bool = True):
        self._send(content, fork=fork)
    
    def send(self, percent: int, status: bool, message: str = "", fork: bool = True) -> None:
        requit_update = False
        
        with self.ups_status_lock:
            if status is True:
                if self.ups_status_old is not True:
                    # Premier retour secteur
                    requit_update = True
            
            else:
                if self.ups_status_old is not False:
                    # Premier exit secteur
                    requit_update = True
                
                elif self.time_off < (time.monotonic() - self.ups_status_false_time):
                    self.ups_status_false_time = time.monotonic()
                    requit_update = True
            
            self.ups_status_old = status
        
        if requit_update:
            red = "🔴 [ false ]"
            green = "🟢 [ true ]"
            message = f"Status: {green if status else red}\nPercent: {percent}\n{message}"
            self._send(message, fork=fork)