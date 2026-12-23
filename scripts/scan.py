#!/usr/bin/env python3
"""Quet cac gateway / bridge cuc bo tren may nay -> assets/services.json

Chay:  python scripts/scan.py
Moi dich vu trong REGISTRY duoc do: TCP connect + HTTP probe (neu co url),
PID va ten tien trinh dang giu cong (netstat + tasklist).
"""
from __future__ import annotations

import csv
import io
import json
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "services.json"
VN = timezone(timedelta(hours=7))

# ---------------------------------------------------------------- registry
# kind: gateway | bridge | tunnel | infra
REGISTRY = [
    {
        "id": "hermes-gateway",
        "name": "Hermes Gateway (default)",
        "kind": "gateway",
        "ports": [8642, 8644],
        "endpoint": "http://127.0.0.1:8642",
        "protocol": "HTTP REST + WebSocket",
        "owner": "hermes gateway run --replace (python)",
        "purpose": "Gateway đa kênh của Hermes: Telegram, webhook, api_server cho mọi profile (multiplex_profiles: true). 8642 = API/health, 8644 = webhook.",
        "config": "~/AppData/Local/hermes/config.yaml",
        "checks": [
            {"port": 8642, "http": "/health", "label": "api"},
            {"port": 8644, "http": "/health", "label": "webhook"},
        ],
        "roles": ["Telegram bots (6 profile)", "webhook /homeassistant", "api_server"],
    },
    {
        "id": "openclaw-gateway",
        "name": "OpenClaw Gateway",
        "kind": "gateway",
        "ports": [18789],
        "endpoint": "http://127.0.0.1:18789",
        "protocol": "HTTP + WebSocket (token auth)",
        "owner": "openclaw gateway --port 18789 (node 26)",
        "purpose": "Gateway OpenClaw (Control UI + kênh Zalo/zalouser), chạy durable từ Startup\\OpenClaw Gateway.vbs.",
        "config": "~/.openclaw/openclaw.json",
        "checks": [{"port": 18789, "http": "/", "label": "control ui"}],
        "roles": ["Zalo bot", "Zalo personal", "Control UI"],
    },
    {
        "id": "bifrost",
        "name": "Bifrost LLM Gateway",
        "kind": "gateway",
        "ports": [8090],
        "endpoint": "http://127.0.0.1:8090",
        "protocol": "HTTP (OpenAI-compatible)",
        "owner": "bifrost-http.exe",
        "purpose": "Gateway định tuyến LLM cục bộ — gom nhiều provider về một endpoint OpenAI-compatible.",
        "config": "bifrost-http.exe (cấu hình nội bộ)",
        "checks": [{"port": 8090, "http": "/", "label": "ui"}],
        "roles": ["provider routing", "OpenAI-compatible API"],
    },
    {
        "id": "cli-proxy-api",
        "name": "CLI Proxy API (EasyCLIProxyAPI / CPA)",
        "kind": "gateway",
        "ports": [8317],
        "endpoint": "http://127.0.0.1:8317",
        "protocol": "HTTP (OpenAI / Gemini / Claude compatible)",
        "owner": "cli-proxy-api.exe (gui: EasyCLIProxyAPI.exe)",
        "purpose": "Cầu nối tài khoản CLI (Codex/Claude/Gemini OAuth) ra API OpenAI-compatible, chọn tay qua cpa-gui.",
        "config": "D:/EasyCLIProxyAPI-v0.2.12-Windows-amd64/cpa-core/config.yaml",
        "checks": [{"port": 8317, "http": "/", "label": "api"}],
        "roles": ["OAuth CLI accounts → API", "model alias"],
    },
    {
        "id": "lmstudio",
        "name": "LM Studio Local Server",
        "kind": "gateway",
        "ports": [1234],
        "endpoint": "http://127.0.0.1:1234/v1",
        "protocol": "HTTP (OpenAI-compatible)",
        "owner": "LM Studio.exe (lmstudio)",
        "purpose": "Server LLM cục bộ (GGUF/llama.cpp) — provider `lmstudio` cho Hermes, được keeper script giữ sống.",
        "config": "~/.lmstudio",
        "checks": [{"port": 1234, "http": "/v1/models", "label": "models"}],
        "roles": ["local GGUF models", "OpenAI-compatible /v1"],
    },
    {
        "id": "tba-local",
        "name": "Telegram Bot API Local Server (Docker)",
        "kind": "gateway",
        "ports": [8081, 8080],
        "endpoint": "http://127.0.0.1:8081/bot",
        "protocol": "HTTP Bot API (self-hosted)",
        "owner": "tba-api-1 (telegram-bot-api) + tba-files-1 (nginx)",
        "purpose": "Telegram Bot API tự host trong Docker — Hermes trỏ base_url về đây (8081 API, 8080 file/bot).",
        "config": "docker compose (tba-api-1, tba-files-1)",
        "checks": [
            {"port": 8081, "http": "/", "label": "bot api"},
            {"port": 8080, "http": "/", "label": "files"},
        ],
        "roles": ["base_url http://127.0.0.1:8081/bot", "file/bot"],
    },
    {
        "id": "epm-pyrevit",
        "name": "pyRevit MCP Server",
        "kind": "bridge",
        "ports": [8000],
        "endpoint": "http://127.0.0.1:8000",
        "protocol": "MCP (HTTP)",
        "owner": "revit-mcp-server main.py --combined (python)",
        "purpose": "Bridge MCP điều khiển Revit/pyRevit (routes 48884) — dùng khi cần thao tác pyRevit.",
        "config": "~/revit-mcp-server",
        "checks": [{"port": 8000, "http": "/", "label": "mcp"}],
        "roles": ["pyRevit routes", "MCP tools"],
    },
    {
        "id": "aec-model-bridge",
        "name": "AEC Model Bridge (panel server)",
        "kind": "bridge",
        "ports": [8787],
        "endpoint": "http://127.0.0.1:8787",
        "protocol": "MCP (panel server, HTTP)",
        "owner": "revit_mcp_server.panel_server (python)",
        "purpose": "Panel server của AEC Model Bridge cho Revit; MCP server `aec-model-bridge` trong Hermes đang tắt (enabled: false), bật khi mở Revit.",
        "config": "C:/ProgramData/AECModelBridge",
        "checks": [{"port": 8787, "http": "/", "label": "panel"}],
        "roles": ["Revit model bridge", "MCP (disabled in Hermes)"],
    },
    {
        "id": "revit-mcp-plugin",
        "name": "Revit MCP Plugin Server (LuDattilo)",
        "kind": "bridge",
        "ports": [],
        "dynamic_port": True,
        "endpoint": "127.0.0.1:8082 (tự dò 8080–8089, ghi mcp-port.txt)",
        "protocol": "MCP (stdio) → TCP tới plugin C# trong Revit",
        "owner": "node revit_mcp_plugin/Commands/RevitMCPCommandSet/server/build/index.js",
        "purpose": "138 tool Revit qua plugin C# (Revit 2027). Cổng TCP chỉ mở khi Revit đang chạy.",
        "config": "Autodesk/Revit/Addins/2027/revit_mcp_plugin",
        "checks": [{"port": 8082, "label": "plugin"}],
        "roles": ["138 MCP tools", "Revit 2027 addin"],
    },
    {
        "id": "obsidian-local-rest",
        "name": "Obsidian Local REST API (MCP)",
        "kind": "bridge",
        "ports": [27124],
        "endpoint": "https://127.0.0.1:27124/mcp/",
        "protocol": "HTTPS + MCP",
        "owner": "Obsidian.exe (plugin Local REST API)",
        "purpose": "MCP server `obsidian` trong Hermes trỏ vào đây; chỉ sống khi Obsidian mở vault G:\\My Drive\\Obsidian.",
        "config": "~/AppData/Local/hermes/config.yaml (mcp_servers.obsidian)",
        "checks": [{"port": 27124, "label": "rest api"}],
        "roles": ["vault notes", "MCP (lazy)"],
    },
    {
        "id": "mcp-stdio",
        "name": "MCP stdio bridges (Hermes quản lý)",
        "kind": "bridge",
        "ports": [],
        "stdio": True,
        "endpoint": "không mở cổng — Hermes spawn theo nhu cầu (lazy)",
        "protocol": "MCP stdio",
        "owner": "Hermes mcp_servers",
        "purpose": "Các cầu công cụ chạy stdio, không có cổng: autocad (file_ipc), notebooklm, agentburn, blender (mcp-for-blender), revit-mcp; aec-model-bridge đang tắt.",
        "config": "~/AppData/Local/hermes/config.yaml → mcp_servers",
        "checks": [],
        "roles": ["autocad", "notebooklm", "agentburn", "blender", "revit-mcp"],
    },
    {
        "id": "cf-tunnel-wetool",
        "name": "Cloudflare Tunnel — wetool",
        "kind": "tunnel",
        "ports": [20241],
        "endpoint": "https://wetool.io.vn → http://localhost:4174",
        "protocol": "Cloudflare Tunnel (cloudflared)",
        "owner": "cloudflared tunnel --config ~/.cloudflared/wetool.yml run wetool",
        "purpose": "Đưa WeTool (vite preview :4174) ra Internet qua tunnel f2b085ba; 20241 là cổng metrics.",
        "config": "~/.cloudflared/wetool.yml",
        "checks": [{"port": 20241, "http": "/metrics", "label": "metrics"}],
        "roles": ["wetool.io.vn", "www.wetool.io.vn"],
    },
    {
        "id": "cf-tunnel-webim",
        "name": "Cloudflare Tunnel — webim-app",
        "kind": "tunnel",
        "ports": [],
        "endpoint": "https://app.webim.vn → http://localhost:4173",
        "protocol": "Cloudflare Tunnel (service hệ thống)",
        "owner": "cloudflared service (cần admin để sửa)",
        "purpose": "Đưa VisBIM (vite preview :4173) ra app.webim.vn; chỉ bật khi service/tunnel chạy.",
        "config": "~/.cloudflared/config.yml",
        "checks": [{"port": 4173, "label": "local preview"}],
        "roles": ["app.webim.vn"],
    },
    {
        "id": "vite-preview",
        "name": "Vite preview (WeTool / VisBIM)",
        "kind": "infra",
        "ports": [4174, 4173],
        "endpoint": "http://localhost:4174 · http://localhost:4173",
        "protocol": "HTTP dev server",
        "owner": "node vite preview (task WetoolApp / VisBIM)",
        "purpose": "Bản build tĩnh đang được tunnel trỏ vào: 4174 = WeTool, 4173 = VisBIM.",
        "config": "~/web-bim-studio",
        "checks": [{"port": 4174, "label": "wetool"}, {"port": 4173, "label": "visbim"}],
        "roles": ["dist-wetool", "dist"],
    },
    {
        "id": "syncthing",
        "name": "Syncthing",
        "kind": "infra",
        "ports": [8384],
        "endpoint": "http://127.0.0.1:8384",
        "protocol": "HTTP UI + sync 22000",
        "owner": "syncthing.exe",
        "purpose": "Đồng bộ file giữa các máy (ứng dụng khác, không phải LLM gateway) — liệt kê cho đủ bản đồ dịch vụ cục bộ.",
        "config": "~/.config/syncthing",
        "checks": [{"port": 8384, "http": "/", "label": "ui"}],
        "roles": ["file sync"],
    },
]


# ---------------------------------------------------------------- helpers
def listening_map() -> dict[int, tuple[int, str]]:
    """port -> (pid, process name) from netstat + tasklist."""
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return {}
    ports: dict[int, int] = {}
    for line in out.splitlines():
        m = re.match(r"\s*TCP\s+(\S+):(\d+)\s+\S+\s+LISTENING\s+(\d+)", line)
        if m:
            ports[int(m.group(2))] = int(m.group(3))
    names: dict[int, str] = {}
    try:
        raw = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20).stdout
        for row in csv.reader(io.StringIO(raw)):
            if len(row) >= 2:
                try:
                    names[int(row[1])] = row[0]
                except ValueError:
                    pass
    except Exception:
        pass
    return {p: (pid, names.get(pid, "")) for p, pid in ports.items()}


def tcp_probe(port: int, timeout: float = 1.2) -> tuple[bool, float]:
    for host in ("127.0.0.1", "::1"):
        t0 = time.perf_counter()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True, round((time.perf_counter() - t0) * 1000, 1)
        except OSError:
            continue
    return False, 0.0


def http_probe(port: int, path: str, timeout: float = 2.5) -> dict:
    last: dict = {}
    for host in ("127.0.0.1", "[::1]"):
        res = _http_probe_host(host, port, path, timeout)
        if res.get("status") or res.get("error") not in ("URLError", "ConnectionRefusedError"):
            return res
        last = res
    return last


def _http_probe_host(host: str, port: int, path: str, timeout: float) -> dict:
    url = f"http://{host}:{port}{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "local-gateways-scan/1"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read(300).decode("utf-8", "replace")
            return {
                "url": url,
                "status": r.status,
                "ms": round((time.perf_counter() - t0) * 1000, 1),
                "snippet": re.sub(r"\s+", " ", body).strip()[:160],
            }
    except urllib.error.HTTPError as e:
        return {"url": url, "status": e.code, "ms": round((time.perf_counter() - t0) * 1000, 1), "snippet": ""}
    except Exception as e:  # noqa: BLE001
        return {"url": url, "status": 0, "error": type(e).__name__, "ms": 0.0, "snippet": ""}


def scan_http_port(port: int, path: str = "/") -> dict:
    ok, ms = tcp_probe(port)
    res = {"port": port, "tcp": ok, "ms": ms}
    if ok:
        res["http"] = http_probe(port, path)
    return res


def main() -> None:
    lm = listening_map()
    services = []
    for svc in REGISTRY:
        checks = []
        for c in svc.get("checks", []):
            r = scan_http_port(c["port"], c.get("http", "/"))
            r["label"] = c.get("label", "")
            if r["tcp"]:
                pid_name = lm.get(c["port"])
                if pid_name:
                    r["pid"], r["process"] = pid_name[0], pid_name[1]
            checks.append(r)
        ports = svc.get("ports") or [c["port"] for c in svc.get("checks", [])]
        live_ports = [c["port"] for c in checks if c["tcp"]]
        if svc.get("stdio"):
            state = "active"
        elif live_ports:
            state = "active"
        else:
            state = "down"
        item = dict(svc)
        item["checks"] = checks
        item["ports"] = ports
        item["live_ports"] = live_ports
        item["state"] = state
        services.append(item)

    payload = {
        "generated_at": datetime.now(VN).isoformat(timespec="seconds"),
        "host": socket.gethostname(),
        "counts": {
            "total": len(services),
            "active": sum(1 for s in services if s["state"] == "active"),
            "down": sum(1 for s in services if s["state"] == "down"),
            "ports": sum(len(s["live_ports"]) for s in services if not s.get("stdio")),
        },
        "services": services,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {OUT} — {payload['counts']}")


if __name__ == "__main__":
    main()
