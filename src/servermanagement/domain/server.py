"""服务器模型。"""
from dataclasses import dataclass


@dataclass
class Server:
    name: str
    host: str
    port: int = 22
    username: str = "root"
    password: str = ""
    key_path: str = ""
    firewall_type: str = "firewalld"