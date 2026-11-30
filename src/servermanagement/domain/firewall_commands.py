"""防火墙命令注册表：按类型分组，参数通过 safe_format 注入。"""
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
        "enable": "ufw --force enable",
        "disable": "ufw disable",
        "reload": "ufw reload",
        "list_rules": "ufw status numbered",
        "allow_port": "ufw allow {port}/{proto}",
        "deny_port": "ufw deny {port}/{proto}",
    },
}