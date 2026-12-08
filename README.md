# Interlimiter

Per-application network traffic control for Windows — block internet access, limit upload/download speeds, enforce data quotas, schedule rules, and switch profiles.

**All features are 100% Free & Open Source under the [MIT License](LICENSE).**

- Website: https://gelkansoft.com/interlimiter/
- Repository: https://github.com/rasimserifbalkan/Interlimiter

## Features

- **Per-Application Blocking**: Block or allow internet access for any program via Windows Firewall rules (`Interlimiter -` prefix). Rules persist even when the app is closed or after reboot.
- **Upload & Download Speed Limits**: Throttle bandwidth per application in KB/s, MB/s, or Mbit/s using kernel-level packet pacing (WinDivert 2.2 / Windows Filtering Platform).
- **Live Traffic Graph & Connection Panel**: Real-time upload/download throughput graphs and active connection visibility.
- **Data Quotas & Over-Limit Alerts**: Configure daily/weekly/monthly data quotas with automatic throttling or blocking and tray notifications.
- **Schedules**: Automatically apply or switch rules based on time-of-day and day-of-week schedules.
- **Profiles**: Save and switch between named rule snapshots (e.g., Work, Gaming).
- **10 Languages & Light/Dark Theme**: English, Turkish, Simplified Chinese, Spanish, Arabic (RTL), Portuguese (Brazil), French, Russian, German, and Hindi, following Windows theme settings.

## Requirements

- Windows 10 / Windows 11
- **Administrator privileges** (required for the WinDivert WFP driver and Windows Firewall rules)
- Python 3.12+

## Running from Source

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run from an **elevated (Administrator)** terminal:

```powershell
python -m interlimiter.main
```

## Running Tests

Install development dependencies and run `pytest`:

```powershell
python -m pip install -r requirements-dev.txt
pytest
```

## How It Works

Interlimiter uses [WinDivert 2.2](https://reqrypt.org/windivert.html) (a signed Windows Filtering Platform driver) for kernel-level packet capture and flow tracking:

- **Blocking** uses Windows Firewall rules prefixed with `Interlimiter -`.
- **Speed Limiting** uses a token-bucket pacer that delays packets rather than dropping them, allowing TCP congestion control to adapt smoothly. When no speed limits are active, the driver operates in passive sniff mode.

## Code Signing

Free code signing provided by [SignPath.io](https://signpath.io/), a certificate signing service for open source developers (via [SignPath Foundation](https://signpath.org/)).

## License

This project is licensed under the [MIT License](LICENSE) — Copyright (c) 2026 Rasim Serif Balkan / Gelkansoft.
