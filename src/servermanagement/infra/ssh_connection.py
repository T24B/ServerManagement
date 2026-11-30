"""SSH 连接池：按 (host, port, username) 缓存 SSHClient，空闲超时自动关闭。"""
import paramiko
import time
import threading


class SSHConnectionPool:
    def __init__(self, idle_timeout: int = 300):
        self._pool: dict[str, paramiko.SSHClient] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._last_used: dict[str, float] = {}
        self._idle_timeout = idle_timeout
        self._global_lock = threading.Lock()

    def get(self, host, port=22, username="root", password=None, key_path=None):
        key = f"{username}@{host}:{port}"
        with self._global_lock:
            if key not in self._pool or self._is_expired(key):
                self._connect(key, host, port, username, password, key_path)
            self._last_used[key] = time.time()
            return self._pool[key], self._locks[key]

    def _is_expired(self, key):
        if key not in self._last_used:
            return True
        return time.time() - self._last_used[key] > self._idle_timeout

    def _connect(self, key, host, port, username, password, key_path):
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        if key_path:
            client.connect(host, port=port, username=username, key_filename=key_path, timeout=15)
        else:
            client.connect(host, port=port, username=username, password=password, timeout=15)
        self._pool[key] = client
        self._locks[key] = threading.Lock()

    def close_all(self):
        with self._global_lock:
            for client in self._pool.values():
                try:
                    client.close()
                except Exception:
                    pass
            self._pool.clear()
            self._locks.clear()
            self._last_used.clear()