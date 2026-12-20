import datetime
import secrets
import socket
import struct
import threading
from typing import Any

import cbor2


class errors:
    class BlockSizeTooLarge(Exception): pass
    class BlockSizeTooLargeOnStream(Exception): pass
    class PeerClosed(Exception): pass

class network:
    def __init__(self, sock: socket.socket, maxSizeBuffer: int = int(0.5 * 1024 *1024)): # 0.5 MB # 0.5 * 1024 *1024
        """
        32bits
        """
        self.sock = sock
        self.debug = False
        self.buffer = b""
        self.lock = threading.RLock() # RLock # Lock
        self.lockRecv = threading.RLock()
        self.lockSend = threading.RLock()
        self.maxSizeBuffer = maxSizeBuffer
    
    def _encodeInt(self, value: int) -> bytes: # I == 4 Go # 4 bytes
        return struct.pack("!I", value)
    
    def _decodeInt(self, value: bytes) -> int:
        return struct.unpack("!I", value)[0]
    
    # pyrefly: ignore[implicit-any-type-argument]
    def _send(self, obj: dict):
        if self.debug:
            print(f"Sending: {str(obj)[:256]}")
        ID = secrets.token_hex(8)
        payload = {"data": obj, "id": ID, "datetime": datetime.datetime.now(datetime.UTC)}  # received
        payload = cbor2.dumps(payload)
        #print(f"Payload size: {len(payload)} bytes")
        size = self._encodeInt(len(payload))
        with self.lockSend:
            self.sock.sendall(size + payload) # msgpack.packb(data)
    
    def _recvall(self, size: int) -> bytes:
        with self.lockRecv:
            while len(self.buffer) < size:
                data = self.sock.recv(size - len(self.buffer))
                if not data:
                    raise errors.PeerClosed("recv 0 bytes")
                
                self.buffer += data
            
            value = self.buffer[:size]
            self.buffer = self.buffer[size:]
            
            return value
    
    # pyrefly: ignore[implicit-any-type-argument]
    def _recv(self) -> dict:
        if self.debug:
            print("Waiting to receive data...")
        dataSize = self._decodeInt(self._recvall(4))
        if dataSize > self.maxSizeBuffer:
            raise errors.BlockSizeTooLarge(f"71 : BUFFER OVERFLOW : data size > maxSizeBuffer, received size_data: {dataSize}, maxSizeBuffer: {self.maxSizeBuffer}")
        dataRaw = self._recvall(dataSize)
        # pyrefly: ignore[implicit-any-type-argument]
        entry: dict = cbor2.loads(dataRaw)
        return entry["data"]
    
    def recv(self):
        return self._recv()
    
    def send(self, obj: dict[Any, Any]):
        self._send(obj)