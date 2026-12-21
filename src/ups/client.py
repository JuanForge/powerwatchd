


from typing import Literal

import src.ups.types


class session:
    def __init__(
        self,
        backend: Literal["0", "1", "2"],
        host: str,
        port: int,
        name: str
    ) -> None:
        if backend == "0":
            raise NotImplementedError()
            from src.ups.backends import mod0
            self.backend = mod0.session(
                host=host,
                port=port,
                ups_name=name
            )
        
        elif backend == "1":
            raise NotImplementedError()
            from src.ups.backends import mod1
            self.backend = mod1.session(
                host=host,
                port=port,
                ups_name=name
            )
        
        elif backend == "2":
            from src.ups.backends import mod2
            self.backend = mod2.session(
                host=host,
                port=port,
                ups_name=name
            )
        
        else:
            raise RuntimeError("Invalid backend number.")
    
    def status(self) -> src.ups.types.Status:
        # pyrefly: ignore[bad-assignment]
        data: src.ups.types.Status = self.backend.status()
        return data