"""命令执行器：只读可重试，变更不重试。"""
from dataclasses import dataclass


@dataclass
class CommandResult:
    success: bool
    output: str
    error: str
    exit_code: int


class CommandExecutor:
    def __init__(self, ssh_client):
        self.ssh = ssh_client

    def execute(self, command: str, timeout: int = 15, is_mutation: bool = False,
                max_retries: int = 2) -> CommandResult:
        retries = max_retries if not is_mutation else 1
        last_result = None
        for _ in range(retries):
            try:
                stdin, stdout, stderr = self.ssh.exec_command(command, timeout=timeout)
                exit_code = stdout.channel.recv_exit_status()
                out = stdout.read().decode("utf-8", errors="replace")
                err = stderr.read().decode("utf-8", errors="replace")
                result = CommandResult(exit_code == 0, out, err, exit_code)
                if result.success or is_mutation:
                    return result
                last_result = result
            except Exception as e:
                last_result = CommandResult(False, "", str(e), -1)
                if is_mutation:
                    break
        return last_result if last_result else CommandResult(False, "", "unknown", -1)