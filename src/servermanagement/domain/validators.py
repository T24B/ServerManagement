"""参数校验与安全命令格式化。"""
import re


def validate_port(port) -> int:
    try:
        p = int(port)
    except (ValueError, TypeError):
        raise ValueError("端口必须是整数")
    if not (1 <= p <= 65535):
        raise ValueError("端口范围 1-65535")
    return p


def validate_protocol(proto: str) -> str:
    if proto not in ("tcp", "udp"):
        raise ValueError("协议必须是 tcp 或 udp")
    return proto


def safe_format(template: str, **kwargs) -> str:
    allowed = {"port", "proto"}
    if not set(kwargs.keys()).issubset(allowed):
        raise ValueError("不允许的参数")
    if "port" in kwargs:
        kwargs["port"] = validate_port(kwargs["port"])
    if "proto" in kwargs:
        kwargs["proto"] = validate_protocol(kwargs["proto"])
    return template.format(**kwargs)