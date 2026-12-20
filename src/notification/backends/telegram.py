import requests


class main:
    def __init__(self, token: str, chat: str) -> None:
        self.token = token
        self.chat = chat
        self.timeout: int = 5
        
        self.error = ""
    
    def event(self, message: str) -> str:
        response = requests.post(
            f"https://api.telegram.org/bot{self.token}/sendMessage",
            json={
                "chat_id": self.chat,
                "parse_mode": "MarkdownV2",
                "text": message
            },
            timeout=self.timeout
        )
        
        if not response.ok:
            self.error = response.text
        
        response.raise_for_status()
        
        return str(response.json())