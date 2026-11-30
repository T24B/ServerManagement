"""连接管理服务：封装 SSH 连接池，提供 executor 获取。"""
from servermanagement.domain.server import Server
from servermanagement.infra.command_executor import CommandExecutor
from servermanagement.infra.ssh_connection import SSHConnectionPool


class ConnectionService:
    def __init__(self, pool: SSHConnectionPool = None):
        self.pool = pool or SSHConnectionPool()

    def get_executor(self, server: Server) -> CommandExecutor:
        client, _ = self.pool.get(
            server.host, server.port, server.username,
            password=server.password, key_path=server.key_path)
        return CommandExecutor(client)

    def close_all(self):
        self.pool.close_all()