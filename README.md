# Pingaster

A compact always-on-top Windows widget that monitors ping latency and availability for up to 8 hosts simultaneously.

![preview](https://i.imgur.com/placeholder.png)

## Features

- **Up to 8 configurable hosts** — domain names or IP addresses
- **Live packet counter** — sent/received packets updated in real time during each poll
- **Average latency** — calculated over the full ping session (default 30 s)
- **Status lamp** — grey → idle · yellow → pinging · green → reachable · red → unreachable
- **External IP display** — fetched automatically at startup
- **Auto-poll** — runs every 15 minutes (configurable)
- **Manual poll** — Ping Now button
- **Settings window** — edit hosts, interval, and ping duration without touching the file
- **Draggable borderless window** — sits in a corner, always on top
- **Russian Windows support** — handles OEM cp866 ping output correctly

## Quick start

1. Download `pingaster.exe` and `config.json` from [Releases](../../releases) into the same folder
2. Double-click `pingaster.exe`

The widget appears in the bottom-right corner of the screen. Drag it anywhere.

## Configuration

Edit `config.json` next to the executable (or use the ⚙ button inside the app):

```json
{
  "hosts": [
    {"name": "Google DNS",  "host": "8.8.8.8"},
    {"name": "Cloudflare",  "host": "1.1.1.1"},
    {"name": "Google",      "host": "google.com"},
    {"name": "Yandex",      "host": "ya.ru"},
    {"name": "My Server",   "host": "192.168.1.1"},
    {"name": "Host 6",      "host": ""},
    {"name": "Host 7",      "host": ""},
    {"name": "Host 8",      "host": ""}
  ],
  "interval_minutes": 15,
  "ping_duration_seconds": 30
}
```

| Field | Description |
|---|---|
| `name` | Display label shown in the widget |
| `host` | IP address or domain to ping. Leave empty to hide the row |
| `interval_minutes` | How often to auto-ping (minimum 1) |
| `ping_duration_seconds` | How long each poll session lasts (minimum 5) |

> The exe reads `config.json` from its own directory. After editing the file manually, reopen the app or click ⚙ → the settings window always reflects the file on disk.

## Build from source

**Requirements:** Python 3.10+, no third-party runtime dependencies.

```bat
pip install pyinstaller
build.bat
```

Output: `dist\pingaster.exe` + `dist\config.json`

## Project structure

```
pingaster/
├── main.py          # Application source
├── config.json      # Default configuration
├── requirements.txt # Build dependency (pyinstaller)
└── build.bat        # One-click build script
```

## License

MIT
