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
    def __init__(
        self,
        sock: socket.socket,
        maxSizeBuffer: int = int(0.5 * 1024 *1024)
    ) -> None: # 0.5 MB # 0.5 * 1024 *1024
        """
        32bits
        """
        self.sock = sock
        self.debug = False
        self.buffer = b""
        
        self.lockRecv = threading.RLock()
        self.lockSend = threading.RLock()
        
        self.maxSizeBuffer = maxSizeBuffer
        
        self.total_sent_pkts = 0
        self.total_sent_pkts_index = 0
        
        self.total_recv_pkts = 0
        self.total_recv_pkts_index = 0
        
        
        self.total_sent_bytes = 0
        self.total_sent_bytes_index = 0
        
        self.total_recv_bytes = 0
        self.total_recv_bytes_index = 0
    
    def get_total_sent(self) -> tuple[int, int]:
        """
        return sum(< pkts >, < bytes >)
        """
        with self.lockSend:
            return (
                self.total_sent_pkts,
                self.total_sent_bytes
            )
    
    def get_total_recv(self) -> tuple[int, int]:
        """
        return sum(< pkts >, < bytes >)
        """
        with self.lockRecv:
            return (
                self.total_recv_pkts,
                self.total_recv_bytes
            )
    
    def take_sent_delta(self) -> tuple[int, int]:
        "return delta(< pkts >, < bytes >)"
        with self.lockSend:
            _pkts = self.total_sent_pkts - self.total_sent_pkts_index
            self.total_sent_pkts_index += _pkts
            
            _bytes = self.total_sent_bytes - self.total_sent_bytes_index
            self.total_sent_bytes_index += _bytes
            
            return (_pkts, _bytes)
    
    def take_recv_delta(self) -> tuple[int, int]:
        "return delta(< pkts >, < bytes >)"
        with self.lockRecv:
            _pkts = self.total_recv_pkts - self.total_recv_pkts_index
            self.total_recv_pkts_index += _pkts
            
            _bytes = self.total_recv_bytes - self.total_recv_bytes_index
            self.total_recv_bytes_index += _bytes
            
            return (_pkts, _bytes)
    
    def _encodeInt(self, value: int) -> bytes: # I == 4 Go # 4 bytes
        return struct.pack("!I", value)
    
    def _decodeInt(self, value: bytes) -> int:
        return struct.unpack("!I", value)[0]
    
    # pyrefly: ignore[implicit-any-type-argument]
    def _send(self, obj: dict):
        if self.debug:
            print(f"Sending: {str(obj)[:256]}")
        
        payload = {
            "data": obj,
            "id": secrets.token_hex(8),
            "datetime": datetime.datetime.now(datetime.UTC)
        }
        # received
        
        payload = cbor2.dumps(payload)
        
        size = self._encodeInt(len(payload))
        
        buffer = size + payload
        buffer_len = len(buffer)
        
        with self.lockSend:
            self.total_sent_bytes += buffer_len
            self.total_sent_pkts += 1
            
            self.sock.sendall(buffer) # msgpack.packb(data)
    
    def _recvall(self, size: int) -> bytes:
        with self.lockRecv:
            while len(self.buffer) < size: # buffer global inutile, cette fais deja tous
                data = self.sock.recv(size - len(self.buffer))
                
                if not data:
                    raise errors.PeerClosed(f"recv {len(data)} bytes")
                
                self.total_recv_bytes += len(data)
                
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
            raise errors.BlockSizeTooLarge(f"BUFFER OVERFLOW: received size: {dataSize}, Size Buffer: {self.maxSizeBuffer}")
        
        dataRaw = self._recvall(dataSize)
        
        # pyrefly: ignore[implicit-any-type-argument]
        entry: dict = cbor2.loads(dataRaw)
        
        with self.lockRecv:
            self.total_recv_pkts += 1
        
        return entry["data"]
    
    def recv(self):
        return self._recv()
    
    def send(self, obj: dict[Any, Any]):
        self._send(obj)