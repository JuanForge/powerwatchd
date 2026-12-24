import ctypes
import os


class load:
    def __init__(self) -> None:
        if os.geteuid() != 0:
            raise PermissionError("Must be root to access I/O ports")
        
        lib = ctypes.CDLL("./libbuzzer_iopl.so")
        lib.beep.argtypes = [ctypes.c_int, ctypes.c_int]
        lib.beep.restype = None
        
        self.lib = lib
    
    def beep(self, freq: int, duration_ms: int) -> None:
        self.lib.beep(freq, duration_ms)

if __name__ == "__main__":
    load().beep(2000, 500)