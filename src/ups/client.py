


from typing import Literal

import src.ups.types


class session:
    def __init__(
        self,
        backend: Literal["2"],
        host: str,
        port: int,
        name: str
    ) -> None:
        if backend == "2":
            from src.ups.backends import mod2
            self.backend = mod2.session(
                host=host,
                port=port,
                ups_name=name
            )
        
        else:
            raise RuntimeError("Invalid backend number.")
    
    def status(self) -> src.ups.types.Status:
        data: src.ups.types.Status = self.backend.status()
        return data