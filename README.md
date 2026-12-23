# local-gateways

Trang tĩnh liệt kê các **gateway** và **bridge** đang dùng trên máy local (cổng, tiến trình, endpoint, trạng thái lần quét gần nhất).

- Live: https://hoangduong314.github.io/local-gateways/
- Dữ liệu: `assets/services.json` (sinh bởi `scripts/scan.py`)
- Trang: `index.html` + `assets/style.css` + `assets/app.js` (thuần HTML/CSS/JS, không build)

## Cập nhật số liệu

```bash
python scripts/scan.py     # ghi đè assets/services.json
git add assets/services.json && git commit -m "chore(scan): update" && git push
```

`scan.py` giữ một REGISTRY khai báo tay (tên, mục đích, tiến trình, cấu hình, cổng cần đo) rồi đo thật:
TCP connect (IPv4 + IPv6), HTTP probe lấy mã trạng thái + độ trễ, và `netstat -ano` + `tasklist` để biết tiến trình/PID đang giữ cổng.

Thêm dịch vụ mới: thêm một entry vào `REGISTRY` trong `scripts/scan.py`, chạy lại scan.

## Phân loại

- **Gateway** — cổng định tuyến LLM / bot / API (Hermes, OpenClaw, Bifrost, CLI Proxy API, LM Studio, Telegram Bot API local).
- **Bridge** — cầu nối công cụ (pyRevit MCP, AEC Model Bridge, Revit MCP plugin, Obsidian Local REST, MCP stdio).
- **Tunnel** — cloudflared đưa dịch vụ cục bộ ra Internet.
- **Hạ tầng** — vite preview, Syncthing.

Trang tĩnh chạy trên HTTPS nên không gọi được `127.0.0.1` (mixed content); trạng thái luôn là ảnh chụp của lần quét gần nhất.
