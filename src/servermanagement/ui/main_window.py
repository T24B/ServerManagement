"""主窗口。"""
import tkinter as tk
from tkinter import Tk
from tkinter import ttk, messagebox

from servermanagement.domain.server import Server
from servermanagement.infra.task_queue import TaskQueue
from servermanagement.services.connection_service import ConnectionService
from servermanagement.services.firewall_service import FirewallService
from servermanagement.ui.firewall_tab import FirewallTab


class MainWindow:
    def __init__(self, root:Tk):
        self.root = root  #主窗口
        self.root.title("ServerManagement - 远程服务器管理")
        self.root.geometry("900x600")

        self.task_queue = TaskQueue()
        self.conn_service = ConnectionService()
        self.fw_service = FirewallService(self.conn_service, self.task_queue)

        self.server_var = tk.StringVar()
        self.servers: list[Server] = []

        self._build_ui()
        self.task_queue.poll(self.root)

    def _build_ui(self):
        # 顶部：服务器选择
        top = ttk.Frame(self.root)
        top.pack(fill="x", padx=10, pady=5)  #横向填满，左右留空10px,上下留空5px

        ttk.Label(top, text="服务器:").pack(side="left")

        self.server_combo = ttk.Combobox(top, textvariable=self.server_var, state="readonly")
        self.server_combo.pack(side="left", padx=5, fill="x", expand=True)

        ttk.Button(top, text="添加服务器", command=self._add_server).pack(side="left", padx=5)

        # 选项卡
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=5)

        self.fw_tab = FirewallTab(self.notebook, self.fw_service, self.server_var, self.get_selected_server)
        self.notebook.add(self.fw_tab, text="防火墙")

    def _add_server(self):
        # 简单弹窗收集信息
        win = tk.Toplevel(self.root)
        win.title("添加服务器")
        win.geometry("400x300")

        fields = {}
        labels = [("名称", "name"), ("主机", "host"), ("端口", "port"),
                  ("用户名", "username"), ("密码", "password"), ("防火墙类型", "fwtype")]
        for i, (label, key) in enumerate(labels):
            ttk.Label(win, text=label).grid(row=i, column=0, padx=5, pady=5, sticky="w")
            if key == "password":
                e = ttk.Entry(win, show="*")
            elif key == "fwtype":
                e = ttk.Combobox(win, values=["firewalld", "ufw"], state="readonly")
                e.set("firewalld")
            else:
                e = ttk.Entry(win)
            e.grid(row=i, column=1, padx=5, pady=5, sticky="ew")
            fields[key] = e
        win.columnconfigure(1, weight=1)

        def save():
            try:
                s = Server(
                    name=fields["name"].get(),
                    host=fields["host"].get(),
                    port=int(fields["port"].get() or 22),
                    username=fields["username"].get() or "root",
                    password=fields["password"].get(),
                    firewall_type=fields["fwtype"].get(),
                )
                self.servers.append(s)
                self.server_combo["values"] = [s.name for s in self.servers]
                if len(self.servers) == 1:
                    self.server_var.set(s.name)
                win.destroy()
            except Exception as e:
                messagebox.showerror("错误", str(e))

        ttk.Button(win, text="保存", command=save).grid(row=len(labels), column=0, columnspan=2, pady=10)

    def get_selected_server(self):
        name = self.server_var.get()
        for s in self.servers:
            if s.name == name:
                return s
        return None

    def on_close(self):
        self.conn_service.close_all()
        self.root.destroy()