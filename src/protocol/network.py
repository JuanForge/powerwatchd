# base protocol : Korixa v0.0.2-alpha
import datetime
import secrets
import socket
import struct
import threading

import cbor2


class errors:
    class BlockSizeTooLarge(Exception): pass
    class BlockSizeTooLargeOnStream(Exception): pass

class network:
    def __init__(self, sock: socket.socket, maxSizeBuffer: int = int(0.5 * 1024 *1024)): # 0.5 MB # 0.5 * 1024 *1024
        """
        Cette version du protocole est physiquement limitée a ce que chaque bloc ne dépasse pas 4 Go.
        """
        self.sock = sock
        self.debug = False
        self.buffer = b""
        self.lock = threading.RLock() # RLock # Lock
        self.lockRecv = threading.RLock()
        self.lockSend = threading.RLock()
        self.maxSizeBuffer = maxSizeBuffer
    
    """
    def _wrapperStream(func):
        def wrapper(*args, **kwargs):
            gen = func(*args, **kwargs)
            next(gen)
            return gen
        return wrapper
    
    
    def _wrapper(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.monotonic_ns()
            result = func(*args, **kwargs)
            end_time = time.monotonic_ns()
            duration_ms = (end_time - start_time) / 1_000_000
            print(f"[Ping] {func.__name__}: {duration_ms:.3f} ms")
            return result
        return wrapper
    """
    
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
            buffer = b""
            while True:
                data = self.sock.recv(size - len(buffer))
                if not data:
                    raise RuntimeError("PKG socket : ERROR : data size == 0")
                buffer += data
                if len(buffer) == size:
                    break
            return buffer
    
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
    
    def recv(self, stream: bool = False):
        return self._recv()
    
    # pyrefly: ignore[implicit-any-type-argument]
    def send(self, obj: dict):
        self._send(obj)
    
    """
    @_wrapperStream
    def sendStream(self):
        raise NotImplementedError("Fonction non encore intégrée")
        total = 0
        while True:
            data = (yield)
            if data is None:
                break
            total += data
            print(f"Reçu: {data}, total: {total}")
        return total
    
    #@_wrapper
    def apiPing(self):
        self._send({"type": "ping"})
        # if self._recv()["status"] == True:
        #     return True
        # else:
        #     return False
    
    @_wrapper
    def apiVersion(self) -> str:
        self._send({"type": "getVesrion"})
        return self._recv()["version"]
    
    @_wrapper
    def apiGetGroupList(self) -> list:
        self._send({"type": "GET-group-LIST"})
        data = self._recv()
        if isinstance(data, dict) and data["status"] == False:
            raise BaseException("V2:143 : Vous devez etre connecté pour obtenir la liste des salons.")
        else:
            return data
    
    @_wrapper
    def apiConnectTextRoom(self, ID: str = None) -> bool:
        self._send({"type": "CONNECT room@chat", "roomID": ID})
        if self._recv()["status"] == True:
            return True
        else:
            raise BaseException("V2:151 : Impossible de se connecter au salon de discussion.")
    
    @_wrapper
    def apiListenTextRoom(self) -> bool:
        self._send({"type": "listen room@chat"})
        if self._recv()["status"] == True:
            return True
        else:
            raise BaseException("Impossible d'écouter le salon de discussion.")
    
    @_wrapper
    def apiSendMessageTextRoom(self, message: str) -> bool:
        self._send({"type": "send-message", "message": message})
        '''
        data = self._recv()
        if data["status"] == True:
            return True
        else:
            raise BaseException("V2:160 : Impossible d'envoyer le message au salon de discussion.")
        '''
    
    @_wrapper
    def apiSyncroTextRoom(self) -> list[dict]:
        '''Future api pour restorer les messages manquants'''
        self._send({"type": "syncro room@chat"})
        data = self._recv()
        print(data)
        if data["status"] == True:
            return data["history"]
        else:
            raise BaseException("V2:171 : Impossible de synchroniser le salon de discussion.")
    
    @_wrapper
    def apiRegister(self, username: str, password: str) -> bool:
        self._send({"type": "register", "Username": username, "Password": password})
        data = self._recv()
        if data.get("status") == True:
            return True
        elif data.get("status") == "already_exists":
            print("Ce username est deja utilisé.")
            return False
        elif data.get("status") == "invalid_username":
            print("Username invalide.")
            return False
        elif data.get("status") == "registration_disabled":
            print("Création de compte désactivée côté serveur.")
        else:
            raise BaseException(f"V2:152 : {data.get('status')}")
    
    @_wrapper
    def apiLogin(self, username: str, password: str) -> bool:
        self._send({"type": "login", "Username": username, "Password": password})
        data = self._recv()
        if data.get("status") == True:
            return True
        elif data.get("status") == "404user":
            print("Compte introuvable")
            return False
        elif data.get("status") == "403user":
            print("Mot de passe invalide.")
            return False
        else:
            raise BaseException(f"V2:164 : {data.get('status')}")
    
    @_wrapper
    def apiConnectAudioRoom(self, ID: str) -> bool:
        self._send({"type": "CONNECT room@audio", "roomID": ID})
        if self._recv()["status"] == True:
            return True
        else:
            return False
    
    def apiSendAudioChunk(self, chunk: bytes, RATE: int, CHANNELS: int, FRAME: int):
        self._send({"type": "AUDIO chunk",
                    "RATE": RATE, "CHANNELS": CHANNELS,
                    "FRAME": FRAME, "chunk": chunk})
    """