"""防火墙服务编排：UI 请求 → 后台任务 → 领域操作。"""

from servermanagement.domain.firewall import FirewallManager
from servermanagement.domain.server import Server


class FirewallService:
    def __init__(self, connection_service, task_queue):
        self.conn = connection_service
        self.task_queue = task_queue

    def check_status(self, server: Server, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.get_status()
        self.task_queue.submit(task, callback=callback)

    def start_firewall(self, server: Server, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.start()
        self.task_queue.submit(task, callback=callback)

    def stop_firewall(self, server: Server, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.stop()
        self.task_queue.submit(task, callback=callback)

    def restart_firewall(self, server: Server, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.restart()
        self.task_queue.submit(task, callback=callback)

    def add_port(self, server: Server, port: int, proto: str, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.add_port(port, proto)
        self.task_queue.submit(task, callback=callback)

    def remove_port(self, server: Server, port: int, proto: str, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.remove_port(port, proto)
        self.task_queue.submit(task, callback=callback)