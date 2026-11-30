"""防火墙选项卡 UI。"""
import tkinter as tk
from tkinter import ttk, messagebox
import tkinter.simpledialog
from typing import Callable

from servermanagement.services.firewall_service import FirewallService


class FirewallTab(ttk.Frame):
    def __init__(self, parent, firewall_service:FirewallService, server_var:tk.StringVar, get_server:Callable):
        super().__init__(parent)
        self.service = firewall_service
        self.server_var = server_var
        self.get_server = get_server
        self._build_ui()

    def _build_ui(self):
        status_frame = ttk.Frame(self)
        status_frame.pack(fill="x", padx=10, pady=5)
        ttk.Label(status_frame, text="防火墙状态:").pack(side="left")
        self.status_label = ttk.Label(status_frame, text="未知", foreground="gray")
        self.status_label.pack(side="left", padx=5)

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

        table_frame = ttk.Frame(self)
        table_frame.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree = ttk.Treeview(table_frame, columns=("port", "proto"), show="headings")
        self.tree.heading("port", text="端口")
        self.tree.heading("proto", text="协议")
        self.tree.pack(fill="both", expand=True)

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
        if not messagebox.askyesno("确认", "确定开启防火墙？"):
            return
        self._disable_buttons()
        server = self.get_server()
        self.service.start_firewall(server, self._on_start_result)

    def _on_start_result(self, result):
        self._enable_buttons()
        if isinstance(result, Exception):
            messagebox.showerror("异常", str(result))
        elif result.success:
            self.status_label.config(text="运行中", foreground="green")
            messagebox.showinfo("成功", "防火墙已开启")
        else:
            messagebox.showerror("失败", result.error or "未知错误")
        self._on_refresh()

    def _on_stop(self):
        if not messagebox.askyesno("确认", "确定关闭防火墙？这可能暴露服务器！"):
            return
        self._disable_buttons()
        server = self.get_server()
        self.service.stop_firewall(server, self._on_stop_result)

    def _on_stop_result(self, result):
        self._enable_buttons()
        if isinstance(result, Exception):
            messagebox.showerror("异常", str(result))
        elif result.success:
            self.status_label.config(text="已停止", foreground="red")
            messagebox.showinfo("成功", "防火墙已关闭")
        else:
            messagebox.showerror("失败", result.error or "未知错误")
        self._on_refresh()

    def _on_restart(self):
        if not messagebox.askyesno("确认", "确定重启防火墙？"):
            return
        self._disable_buttons()
        server = self.get_server()
        self.service.restart_firewall(server, self._on_restart_result)

    def _on_restart_result(self, result):
        self._enable_buttons()
        if isinstance(result, Exception):
            messagebox.showerror("异常", str(result))
        elif result.success:
            messagebox.showinfo("成功", "防火墙已重启")
        else:
            messagebox.showerror("失败", result.error or "未知错误")
        self._on_refresh()

    def _on_refresh(self):
        self._disable_buttons()
        server = self.get_server()
        self.service.check_status(server, self._on_status_result)

    def _on_status_result(self, status):
        self._enable_buttons()
        if isinstance(status, Exception):
            messagebox.showerror("异常", str(status))
            return
        if status.running:
            self.status_label.config(text="运行中", foreground="green")
        else:
            self.status_label.config(text="已停止", foreground="red")
        self.tree.delete(*self.tree.get_children())
        for p in status.ports:
            self.tree.insert("", "end", values=(p.port, p.protocol))

    def _on_add_port(self):
        port = tk.simpledialog.askstring("添加端口", "端口号:")
        if not port:
            return
        proto = tk.simpledialog.askstring("协议", "tcp 或 udp:")
        if not proto:
            return
        server = self.get_server()
        self.service.add_port(server, int(port), proto, self._on_add_result)

    def _on_add_result(self, result):
        if isinstance(result, Exception):
            messagebox.showerror("异常", str(result))
        elif result.success:
            messagebox.showinfo("成功", "端口已添加")
        else:
            messagebox.showerror("失败", result.error or "未知错误")
        self._on_refresh()

    def _on_remove_port(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("提示", "请先选中一行")
            return
        item = self.tree.item(sel[0])
        port, proto = item["values"]
        if not messagebox.askyesno("确认", f"删除端口 {port}/{proto}？"):
            return
        server = self.get_server()
        self.service.remove_port(server, int(port), proto, self._on_remove_result)

    def _on_remove_result(self, result):
        if isinstance(result, Exception):
            messagebox.showerror("异常", str(result))
        elif result.success:
            messagebox.showinfo("成功", "端口已删除")
        else:
            messagebox.showerror("失败", result.error or "未知错误")
        self._on_refresh()