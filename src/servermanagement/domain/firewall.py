"""防火墙领域模型与管理器。"""
import threading
from dataclasses import dataclass, field
from typing import List

from servermanagement.domain.firewall_commands import FIREWALL_COMMANDS
from servermanagement.domain.validators import safe_format
from servermanagement.infra.command_executor import CommandResult


@dataclass
class PortRule:
    port: int
    protocol: str


@dataclass
class FirewallStatus:
    running: bool
    firewall_type: str
    ports: List[PortRule] = field(default_factory=list)


class FirewallManager:
    def __init__(self, executor, firewall_type: str = "firewalld"):
        self.executor = executor
        self.firewall_type = firewall_type
        self._lock = threading.Lock()

    def _cmds(self):
        return FIREWALL_COMMANDS.get(self.firewall_type, {})

    def get_status(self) -> FirewallStatus:
        cmds = self._cmds()
        r = self.executor.execute(cmds.get("status", "echo unknown"), is_mutation=False)
        running = r.success and ("active" in r.output.lower() or "Status: active" in r.output)
        ports = []
        if running:
            r2 = self.executor.execute(cmds.get("list_ports", "echo"), is_mutation=False)
            if r2.success:
                ports = self._parse_ports(r2.output)
        return FirewallStatus(running, self.firewall_type, ports)

    def _parse_ports(self, output: str) -> List[PortRule]:
        ports = []
        for token in output.split():
            token = token.strip()
            if "/" in token:
                parts = token.split("/")
                if len(parts) == 2:
                    try:
                        ports.append(PortRule(int(parts[0]), parts[1]))
                    except ValueError:
                        pass
        return ports

    def start(self) -> CommandResult:
        with self._lock:
            return self.executor.execute(self._cmds()["start"], is_mutation=True)

    def stop(self) -> CommandResult:
        with self._lock:
            return self.executor.execute(self._cmds()["stop"], is_mutation=True)

    def restart(self) -> CommandResult:
        with self._lock:
            return self.executor.execute(self._cmds()["restart"], is_mutation=True)

    def add_port(self, port: int, proto: str) -> CommandResult:
        with self._lock:
            cmd = safe_format(self._cmds()["add_port"], port=port, proto=proto)
            r = self.executor.execute(cmd, is_mutation=True)
            if r.success and "reload" in self._cmds():
                self.executor.execute(self._cmds()["reload"], is_mutation=True)
            return r

    def remove_port(self, port: int, proto: str) -> CommandResult:
        with self._lock:
            cmd = safe_format(self._cmds()["remove_port"], port=port, proto=proto)
            r = self.executor.execute(cmd, is_mutation=True)
            if r.success and "reload" in self._cmds():
                self.executor.execute(self._cmds()["reload"], is_mutation=True)
            return r