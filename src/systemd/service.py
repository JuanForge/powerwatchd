import time
import traceback

from pydbus import SystemBus

timeout = 20

def start(name: str, bus: SystemBus, lock: bool) -> bool|None:
    deadline = time.monotonic() + timeout
    try:
        systemd1 = bus.get(".systemd1")
        full_unit_name = f"{name}.service"
        
        _tmp_job_path = systemd1.StartUnit(full_unit_name, "replace")
        
        unit_path = systemd1.GetUnit(full_unit_name)
        unit = bus.get(".systemd1", unit_path)
        
        while lock:
            state = unit.ActiveState
            
            if state == "active" or state == "failed":
                break
            
            if time.monotonic() > deadline:
                print(f"{name} : timeout state {state}")
                return None
            
            time.sleep(0.5)
        return True
    except Exception:  # noqa: BLE001
        print(f"{name} : [ERREUR] Impossible de démarrer le service : {traceback.format_exc()}")
        return False

def stop(name: str, bus: SystemBus, lock: bool) -> bool|None:
    deadline = time.monotonic() + timeout
    try:
        systemd1 = bus.get(".systemd1")
        full_unit_name = f"{name}.service"
        
        __tmp_job_path = systemd1.StopUnit(full_unit_name, "replace")
        
        unit_path = systemd1.GetUnit(full_unit_name)
        unit = bus.get(".systemd1", unit_path)
        
        while lock:
            state = unit.ActiveState
            
            if state == "inactive" or state == "failed":
                break
            
            if time.monotonic() > deadline:
                print(f"{name} : timeout state {state}")
                return None
            
            time.sleep(0.5)
        return True
    except Exception:  # noqa: BLE001
        print(f"{name} : [ERREUR] Impossible d'arrêter le service : {traceback.format_exc()}")
        return False