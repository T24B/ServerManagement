# ServerManagement 图形化远程服务器管理工具 — 编程设计架构

## 1. 设计目标

- 图形化桌面应用（Tkinter/PyQt），连接远程 Linux 服务器
- 防火墙管理：状态检查、开启/关闭/重启、端口列表与增删
- 可扩展到其它功能（服务管理、文件管理、用户管理等）
- 安全：命令注入防护、变更操作二次确认、SSH 连接复用
- 响应性：UI 不因 SSH 操作而卡死

## 2. 整体分层架构

```
┌─────────────────────────────────────────────────┐
│  UI 表现层 (ui/)                                │
│  菜单、按钮、表格、弹窗、状态栏                 │
│  只展示与上报事件，严禁拼接命令                  │
├─────────────────────────────────────────────────┤
│  应用服务层 (services/)                         │
│  连接生命周期、任务编排、状态同步                │
├─────────────────────────────────────────────────┤
│  领域/命令层 (domain/)                          │
│  防火墙状态查询、端口增删、重启服务              │
│  命令模板注册表，参数校验与转义                 │
├─────────────────────────────────────────────────┤
│  基础设施层 (infra/)                            │
│  SSH 连接池、命令执行器、日志、任务队列          │
└─────────────────────────────────────────────────┘
```

### 关键约束

- UI 层严禁直接调用 SSH 或拼接命令字符串
- 只读命令可重试；变更命令（开启防火墙、添加端口）不自动重试
- 变更操作串行化：同一台服务器的防火墙规则变更必须排队
- 按钮点击后立即禁用，直到后台返回结果

## 3. 目录结构

```
src/servermanagement/
├── __init__.py
├── main.py                  # 入口
├── app.py                   # 应用主类
├── config.py                # 配置
├── infra/
│   ├── __init__.py
│   ├── ssh_connection.py    # SSH 连接池
│   ├── command_executor.py  # 命令执行器
│   ├── task_queue.py        # 后台任务队列
│   └── logger.py            # 日志
├── domain/
│   ├── __init__.py
│   ├── firewall.py          # 防火墙领域模型
│   ├── firewall_commands.py # 命令注册表
│   ├── server.py            # 服务器模型
│   └── validators.py        # 参数校验
├── services/
│   ├── __init__.py
│   ├── connection_service.py# 连接管理服务
│   ├── firewall_service.py  # 防火墙服务编排
│   └── port_service.py      # 端口管理服务
└── ui/
    ├── __init__.py
    ├── main_window.py       # 主窗口
    ├── server_panel.py      # 服务器选择面板
    ├── firewall_tab.py      # 防火墙选项卡
    ├── port_table.py        # 端口表格组件
    ├── dialogs.py           # 弹窗（添加端口、确认）
    └── styles.py            # 样式
```

## 4. 核心模块设计

### 4.1 SSH 连接池 (infra/ssh_connection.py)

```python
import paramiko
import time
import threading

class SSHConnectionPool:
    """按 (host, port, username) 缓存 SSHClient，空闲超时自动关闭。"""
    def __init__(self, idle_timeout: int = 300):
        self._pool: dict[str, paramiko.SSHClient] = {}
        self._locks: dict[str, threading.Lock] = {}
        self._last_used: dict[str, float] = {}
        self._idle_timeout = idle_timeout

    def get(self, host, port, username, password=None, key_path=None) -> paramiko.SSHClient:
        key = f"{username}@{host}:{port}"
        if key not in self._pool or self._is_expired(key):
            self._connect(key, host, port, username, password, key_path)
        self._last_used[key] = time.time()
        return self._pool[key]

    def _connect(self, key, host, port, username, password, key_path):
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        if key_path:
            client.connect(host, port=port, username=username, key_filename=key_path, timeout=15)
        else:
            client.connect(host, port=port, username=username, password=password, timeout=15)
        self._pool[key] = client
        self._locks[key] = threading.Lock()
```

### 4.2 命令执行器 (infra/command_executor.py)

```python
import subprocess
from dataclasses import dataclass

@dataclass
class CommandResult:
    success: bool
    output: str
    error: str
    exit_code: int

class CommandExecutor:
    """只读命令可重试；变更命令不重试。"""
    def __init__(self, ssh_client):
        self.ssh = ssh_client

    def execute(self, command: str, timeout: int = 15, is_mutation: bool = False,
                max_retries: int = 1) -> CommandResult:
        retries = max_retries if not is_mutation else 1
        last_result = None
        for attempt in range(retries):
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
        return last_result
```

### 4.3 后台任务队列 (infra/task_queue.py)

```python
import threading
import queue

class TaskQueue:
    """后台执行 SSH 任务，结果通过 queue 回传主线程。"""
    def __init__(self):
        self._queue = queue.Queue()
        self._thread = None

    def submit(self, func, *args, callback=None, **kwargs):
        def worker():
            result = func(*args, **kwargs)
            self._queue.put((callback, result))
        t = threading.Thread(target=worker, daemon=True)
        t.start()

    def poll(self, root):
        """在 UI 主线程中轮询结果。"""
        try:
            while True:
                callback, result = self._queue.get_nowait()
                if callback:
                    callback(result)
        except queue.Empty:
            pass
        root.after(100, lambda: self.poll(root))
```

### 4.4 命令注册表 (domain/firewall_commands.py)

```python
FIREWALL_COMMANDS = {
    "firewalld": {
        "status": "systemctl is-active firewalld",
        "state": "firewall-cmd --state",
        "list_ports": "firewall-cmd --list-ports",
        "add_port": "firewall-cmd --add-port={port}/{proto} --permanent",
        "remove_port": "firewall-cmd --remove-port={port}/{proto} --permanent",
        "reload": "firewall-cmd --reload",
        "start": "systemctl start firewalld",
        "stop": "systemctl stop firewalld",
        "restart": "systemctl restart firewalld",
    },
    "ufw": {
        "status": "ufw status",
        "enable": "ufw enable",
        "disable": "ufw disable",
        "reload": "ufw reload",
        "list_rules": "ufw status numbered",
        "allow_port": "ufw allow {port}/{proto}",
        "deny_port": "ufw deny {port}/{proto}",
    },
    "iptables": {
        "status": "systemctl is-active iptables",
        "list_rules": "iptables -L -n --line-numbers",
    },
}
```

### 4.5 参数校验 (domain/validators.py)

```python
import re

def validate_port(port: str) -> int:
    try:
        p = int(port)
    except ValueError:
        raise ValueError("端口必须是整数")
    if not (1 <= p <= 65535):
        raise ValueError("端口范围 1-65535")
    return p

def validate_protocol(proto: str) -> str:
    if proto not in ("tcp", "udp"):
        raise ValueError("协议必须是 tcp 或 udp")
    return proto

def safe_format(template: str, **kwargs) -> str:
    """安全格式化命令模板，防止注入。"""
    # 只允许预定义的占位符
    allowed = {"port", "proto"}
    if not set(kwargs.keys()).issubset(allowed):
        raise ValueError("不允许的参数")
    # 校验参数
    if "port" in kwargs:
        kwargs["port"] = validate_port(kwargs["port"])
    if "proto" in kwargs:
        kwargs["proto"] = validate_protocol(kwargs["proto"])
    return template.format(**kwargs)
```

### 4.6 防火墙领域 (domain/firewall.py)

```python
from dataclasses import dataclass
from typing import List

@dataclass
class PortRule:
    port: int
    protocol: str

@dataclass
class FirewallStatus:
    running: bool
    firewall_type: str  # firewalld / ufw / iptables
    ports: List[PortRule]

class FirewallManager:
    def __init__(self, executor, firewall_type: str = "firewalld"):
        self.executor = executor
        self.firewall_type = firewall_type
        self._lock = threading.Lock()

    def get_status(self) -> FirewallStatus:
        cmds = FIREWALL_COMMANDS[self.firewall_type]
        # 查询状态
        r = self.executor.execute(cmds["status"], is_mutation=False)
        running = r.success and "active" in r.output.lower()
        # 查询端口
        ports = []
        if running:
            r2 = self.executor.execute(cmds["list_ports"], is_mutation=False)
            if r2.success:
                ports = self._parse_ports(r2.output)
        return FirewallStatus(running, self.firewall_type, ports)

    def start(self) -> CommandResult:
        with self._lock:
            return self.executor.execute(
                FIREWALL_COMMANDS[self.firewall_type]["start"], is_mutation=True)

    def stop(self) -> CommandResult:
        with self._lock:
            return self.executor.execute(
                FIREWALL_COMMANDS[self.firewall_type]["stop"], is_mutation=True)

    def restart(self) -> CommandResult:
        with self._lock:
            return self.executor.execute(
                FIREWALL_COMMANDS[self.firewall_type]["restart"], is_mutation=True)

    def add_port(self, port: int, proto: str) -> CommandResult:
        with self._lock:
            cmd = safe_format(
                FIREWALL_COMMANDS[self.firewall_type]["add_port"],
                port=port, proto=proto)
            r = self.executor.execute(cmd, is_mutation=True)
            # 重新加载
            if r.success:
                self.executor.execute(
                    FIREWALL_COMMANDS[self.firewall_type]["reload"], is_mutation=True)
            return r

    def remove_port(self, port: int, proto: str) -> CommandResult:
        with self._lock:
            cmd = safe_format(
                FIREWALL_COMMANDS[self.firewall_type]["remove_port"],
                port=port, proto=proto)
            r = self.executor.execute(cmd, is_mutation=True)
            if r.success:
                self.executor.execute(
                    FIREWALL_COMMANDS[self.firewall_type]["reload"], is_mutation=True)
            return r
```

### 4.7 应用服务层 (services/firewall_service.py)

```python
class FirewallService:
    """编排 UI 请求与领域操作，管理状态同步。"""
    def __init__(self, connection_service, task_queue):
        self.conn = connection_service
        self.task_queue = task_queue

    def check_status(self, server, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.get_status()
        self.task_queue.submit(task, callback=callback)

    def start_firewall(self, server, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.start()
        self.task_queue.submit(task, callback=callback)

    def add_port(self, server, port, proto, callback):
        def task():
            executor = self.conn.get_executor(server)
            mgr = FirewallManager(executor, server.firewall_type)
            return mgr.add_port(port, proto)
        self.task_queue.submit(task, callback=callback)
```

### 4.8 UI 层 (ui/firewall_tab.py)

```python
import tkinter as tk
from tkinter import ttk, messagebox

class FirewallTab(ttk.Frame):
    def __init__(self, parent, firewall_service, server_var):
        super().__init__(parent)
        self.service = firewall_service
        self.server_var = server_var
        self._build_ui()

    def _build_ui(self):
        # 状态栏
        status_frame = ttk.Frame(self)
        status_frame.pack(fill="x", padx=10, pady=5)
        ttk.Label(status_frame, text="防火墙状态:").pack(side="left")
        self.status_label = ttk.Label(status_frame, text="未知", foreground="gray")
        self.status_label.pack(side="left", padx=5)

        # 控制按钮
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", padx=10, pady=5)
        self.start_btn = ttk.Button(btn_frame, text="开启防火墙", command=self._on_start)
        self.start_btn.pack(side="left", padx=5)
        self.stop_btn = ttk.Button(btn_frame, text="关闭防火墙", command=self._on_stop)
        self.stop_btn.pack(side="left", padx=5)
        self.restart_btn = ttk.Button(btn_frame, text="重启防火墙", command=self._on_restart)
        self.restart_btn.pack(side="left", padx=5)
        self.refresh_btn = ttk.Button(btn_frame, text="刷新状态", command=self._on_refresh)
        self.refresh_btn.pack(side="left", padx=5)

        # 端口表格
        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree = ttk.Treeview(table_frame, columns=("port", "proto"), show="headings")
        self.tree.heading("port", text="端口")
        self.tree.heading("proto", text="协议")
        self.tree.pack(fill="both", expand=True)

        # 添加端口按钮
        add_frame = ttk.Frame(self)
        add_frame.pack(fill="x", padx=10, pady=5)
        ttk.Button(add_frame, text="添加端口", command=self._on_add_port).pack(side="left")
        ttk.Button(add_frame, text="删除选中", command=self._on_remove_port).pack(side="left", padx=5)

    def _disable_buttons(self):
        for btn in (self.start_btn, self.stop_btn, self.restart_btn, self.refresh_btn):
            btn.config(state="disabled")

    def _enable_buttons(self):
        for btn in (self.start_btn, self.stop_btn, self.restart_btn, self.refresh_btn):
            btn.config(state="normal")

    def _on_start(self):
        self._disable_buttons()
        server = self.server_var.get()
        self.service.start_firewall(server, self._on_start_result)

    def _on_start_result(self, result):
        self._enable_buttons()
        if result.success:
            self.status_label.config(text="运行中", foreground="green")
            messagebox.showinfo("成功", "防火墙已开启")
        else:
            messagebox.showerror("失败", result.error)
        self._on_refresh()

    def _on_refresh(self):
        self._disable_buttons()
        server = self.server_var.get()
        self.service.check_status(server, self._on_status_result)

    def _on_status_result(self, status):
        self._enable_buttons()
        if status.running:
            self.status_label.config(text="运行中", foreground="green")
        else:
            self.status_label.config(text="已停止", foreground="red")
        # 更新端口表格
        self.tree.delete(*self.tree.get_children())
        for p in status.ports:
            self.tree.insert("", "end", values=(p.port, p.protocol))
```

## 5. 关键流程时序（以"开启防火墙"为例）

1. UI：用户点击"开启防火墙" → 按钮禁用，显示"执行中..."
2. 应用服务层：将任务提交给后台线程
3. 领域层：调用 `FIREWALL_COMMANDS["firewalld"]["start"]`
4. 基础设施层：SSH 执行 `systemctl start firewalld`
5. 回调：结果放入 result_queue
6. UI 主线程：`root.after` 轮询到结果 → 更新状态标签，恢复按钮

## 6. 安全设计

| 风险 | 防护措施 |
|------|----------|
| 命令注入 | 命令模板注册表 + 参数类型校验 + `safe_format` |
| 重复执行 | 变更按钮点击后立即禁用 |
| 并发冲突 | 每台服务器一个 `threading.Lock` |
| SSH 密码泄露 | 连接池缓存，不重复传输密码 |
| 关闭防火墙风险 | 二次确认弹窗 + 红色按钮样式 |

## 7. 扩展点

- 新增功能模块：在 `domain/` 和 `services/` 中添加对应模块，在 UI 中添加新 Tab
- 新增防火墙类型：在 `FIREWALL_COMMANDS` 中添加条目
- 新增服务器类型：扩展 `Server` 模型和 `ConnectionService`
- 配置持久化：使用 `config.py` + JSON/YAML 存储服务器列表

## 8. 依赖

```toml
dependencies = [
    "paramiko>=3.4",
    "cryptography>=42.0",
]
```

## 9. 后续开发建议

1. 先实现 SSH 连接与命令执行器（基础设施层）
2. 再实现防火墙领域模块 + 命令注册表
3. 然后实现应用服务层
4. 最后实现 UI 层
5. 测试：先用 mock SSH 客户端验证领域逻辑，再集成真实服务器
