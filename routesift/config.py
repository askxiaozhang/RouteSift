"""Application settings and paths anchored to the repository root."""

import os
import socket
from ipaddress import IPv4Address, ip_address, ip_network
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = ROOT / "static"
RESOURCES_DIR = ROOT / "resources"
load_dotenv(ROOT / ".env")
HOST = "127.0.0.1"
PORT = int(os.environ.get("AUDITOR_PORT", "18765"))
BIND_HOST = os.environ.get("AUDITOR_BIND_HOST", "").strip()
if BIND_HOST and BIND_HOST != "0.0.0.0":
    raise RuntimeError("AUDITOR_BIND_HOST 仅支持留空或设为 0.0.0.0")
LAN_IP = os.environ.get("AUDITOR_LAN_IP", "").strip()
LAN_PORT = int(os.environ.get("AUDITOR_LAN_PORT", str(PORT + 1)))
LAN_PASSWORD = os.environ.get("AUDITOR_LAN_PASSWORD", "")
LAN_USER = "routesift"
MODULE_TOKEN = os.environ.get("SHADOWROCKET_MODULE_TOKEN", "").strip()
RULES_TOKEN = os.environ.get("ROUTESIFT_RULES_TOKEN", "").strip()
PRIVATE_V4_NETWORKS = tuple(map(ip_network, ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")))
PRIVATE_NETWORKS = (*PRIVATE_V4_NETWORKS, ip_network("fc00::/7"))


def _valid_token(value):
    return len(value) >= 32 and all(c.isascii() and (c.isalnum() or c in "-_") for c in value)


def is_private_ip(value):
    if not value:
        return False
    try:
        address = ip_address(value)
    except ValueError:
        return False
    return any(address.version == network.version and address in network for network in PRIVATE_NETWORKS)


def is_loopback_host(value):
    return value in {"127.0.0.1", "::1", "localhost"}


def detect_lan_ip():
    """Detect the primary private IPv4 address via kernel routing without sending packets."""
    for probe in ("192.0.2.1", "10.255.255.1", "172.16.255.1", "192.168.255.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.connect((probe, 80))
                candidate = sock.getsockname()[0]
            address = IPv4Address(candidate)
            if any(address in network for network in PRIVATE_V4_NETWORKS):
                return str(address)
        except (OSError, ValueError):
            continue
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = IPv4Address(info[4][0])
            if any(address in network for network in PRIVATE_V4_NETWORKS):
                return str(address)
    except (OSError, ValueError):
        pass
    return None


def lan_host(raw=None, password=None):
    target = LAN_IP if raw is None else raw.strip()
    secret = LAN_PASSWORD if password is None else password
    if not target:
        return None
    if target.lower() == "auto":
        detected = detect_lan_ip()
        if not detected:
            raise RuntimeError("无法自动识别私有 IPv4 局域网地址，请手动设置 AUDITOR_LAN_IP")
        target = detected
    try:
        address = IPv4Address(target)
    except ValueError as exc:
        raise RuntimeError("AUDITOR_LAN_IP 必须是本机的局域网 IPv4 地址或 auto") from exc
    if not any(address in network for network in PRIVATE_V4_NETWORKS):
        raise RuntimeError("AUDITOR_LAN_IP 必须位于私有 IPv4 网段")
    if not secret:
        raise RuntimeError("启用局域网访问时请设置 AUDITOR_LAN_PASSWORD")
    return str(address)


def allowed_hosts(raw=None):
    value = os.environ.get("AUDITOR_ALLOWED_HOSTS", "") if raw is None else raw
    hosts = []
    for item in value.split(","):
        host = item.strip().lower()
        if not host:
            continue
        if any(char in host for char in " /\\?#@") or (host.startswith("*") and not host.startswith("*.")):
            raise RuntimeError(f"AUDITOR_ALLOWED_HOSTS 包含无效主机名：{item.strip()}")
        if host not in hosts:
            hosts.append(host)
    return tuple(hosts)


def controller_url(raw=None, bind_host=None):
    value = os.environ.get("MIHOMO_URL", "ws://127.0.0.1:9090/connections") if raw is None else raw
    effective_bind = BIND_HOST if bind_host is None else bind_host
    try:
        parsed = urlsplit(value)
        parsed.port  # Validate a custom port.
    except ValueError as exc:
        raise RuntimeError("MIHOMO_URL 的端口或地址无效") from exc
    hostname = parsed.hostname
    host_allowed = (
        is_loopback_host(hostname)
        or (effective_bind and hostname == "host.docker.internal")
        or is_private_ip(hostname)
    )
    if (
        parsed.scheme not in {"ws", "wss"}
        or not host_allowed
        or parsed.path.rstrip("/") != "/connections"
        or parsed.username is not None or parsed.fragment or parsed.query
    ):
        raise RuntimeError("MIHOMO_URL 必须是回环或私有局域网地址上的 WebSocket /connections")
    return value


def controller_scope(url):
    hostname = urlsplit(url).hostname
    if is_loopback_host(hostname) or hostname == "host.docker.internal":
        return "local"
    return "lan"


LAN_HOST = lan_host()
EXTRA_ALLOWED_HOSTS = allowed_hosts()
if BIND_HOST and LAN_HOST and LAN_PORT == PORT:
    raise RuntimeError("容器模式下 AUDITOR_LAN_PORT 不能与 AUDITOR_PORT 相同")
MODULE_PATH = (
    f"/rules/ios/{MODULE_TOKEN}/routesift-ios.sgmodule"
    if LAN_HOST and _valid_token(MODULE_TOKEN)
    else ""
)
MIHOMO_RULES_PREFIX = (
    f"/rules/mihomo/{RULES_TOKEN}"
    if LAN_HOST and _valid_token(RULES_TOKEN)
    else ""
)

DATABASE_PATH = (ROOT / Path(os.environ.get("AUDITOR_DB", "data/traffic.db")).expanduser()).resolve()
MIHOMO_SECRET = os.environ.get("MIHOMO_SECRET", "")
PHONE_LOG_URL = os.environ.get("SHADOWROCKET_LOG_URL", "").strip()
PHONE_LOG_TZ = os.environ.get("SHADOWROCKET_LOG_TZ", "Asia/Singapore")
