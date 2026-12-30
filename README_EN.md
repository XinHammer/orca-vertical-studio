<div align="center">

# Orca Vertical Studio v2.0

**Desktop-Pinned Windows 10/11 Multi-Agent & Hardware Command Studio for Portrait & Landscape Monitors**

Win32 Desktop-Pinned (survives `Win + D`) · L0 Chief-of-Staff Cockpit · Live Collab Flow Graph · 2×3 Equal Panorama + Action Inbox · 1-Click AI Install

[![GitHub Stars](https://img.shields.io/github/stars/XinHammer/orca-vertical-studio?style=for-the-badge&logo=github&color=3AA2FF&label=Star%20This%20Repo)](https://github.com/XinHammer/orca-vertical-studio/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](./LICENSE)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/XinHammer/orca-vertical-studio)
[![Website](https://img.shields.io/badge/XinHammer-xinhammer.cn-E8C97E?style=for-the-badge)](https://xinhammer.cn)

[简体中文](./README.md) · [English](./README_EN.md) · [AI 1-Click Setup Playbook](./AI_SETUP.md)

> **Built and open-sourced by XinHammer ([xinhammer.cn](https://xinhammer.cn)). If this studio upgrades your desktop, drop a ⭐ Star at the top right!**

</div>

---

## What's New in v2.0

- **Obsidian-Gold L0 Chief-of-Staff Cockpit**: Dedicated top-left executive cockpit with rotating dual orbital rings, live status pill, frosted briefing tray, 4 live KPIs, and 1-click chat jump.
- **Live Collaboration Flow Graph**: Strictly read-only local Orca `orchestration.db` listener showing real-time dispatches, reviews, and handoffs with glowing cubic Bézier pipes, comet-tail energy packets, hover spotlight, and calm radar standby when idle (zero stale history).
- **Strict 2×3 Equal Panorama Grid + Bottom-Right Action Inbox**:
  - 5 equal-width, equal-height custom team rooms (syncs automatically with local Orca sidebar folders or customizable via `config.json`) featuring clean neutral `Lead` tags;
  - 6th cell **Action Inbox** auto-sorted by **Urgent (>3m Red) > Needs You (Amber) > Completed (Emerald) > Today's Deliveries**, click any row to jump directly to its Orca chat.
- **Visual & Telemetry Refinements**:
  - Crisp `Noto Sans SC Medium` + `DIN Next LT Pro` typography stack (eliminates Windows Qt weight-600 Thin blur);
  - Custom 56×56 vector `WeatherIconWidget` synced with Open-Meteo WMO weather codes;
  - 5-sample trimmed rolling CPU average ring (eliminates momentary 100% burst jitter);
  - Optional companion **Quick Memo** desktop widget (`--memo`) with 2-second external hot-reload & atomic `.tmp` writes for AI reminder pushes.

---

## 1-Click Install via Your AI Agent

Paste this single prompt into **Orca / Claude Code / Codex / Cursor / Antigravity**:

```text
Clone and install https://github.com/XinHammer/orca-vertical-studio following AI_SETUP.md: run install.ps1 to auto-detect my monitor orientation (portrait or landscape), install dependencies, generate config.json, and launch it pinned to my desktop. Connect to my local Orca agents if installed, otherwise launch Demo Mode in English (-Lang en).
```

---

## Previews (100% Fictional Demo Data)

### Portrait Mode (Vertical Monitor · L0 Cockpit + Live Flow Graph + 6 Cards + 2×3 Equal Panorama)
<p align="center">
  <img src="./assets/preview_portrait.png" alt="Portrait Preview" width="520" />
</p>

### Landscape Mode (Widescreen Monitor · Right-Docked Adaptive 2-Column)
<p align="center">
  <img src="./assets/preview_landscape.png" alt="Landscape Preview" width="840" />
</p>

---

## Manual 1-Click Install (PowerShell)

```powershell
git clone https://github.com/XinHammer/orca-vertical-studio.git
cd orca-vertical-studio

# Auto-detects monitor orientation & Orca CLI, creates .venv, launches Desktop-Pinned
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Lang en

# Landscape right-docked + Windows Startup auto-launch:
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Orientation landscape -Position right -Lang en -Startup

# Portrait bottom-docked with matching wallpaper + Quick Memo:
python orca_vertical_studio.pyw --orientation portrait --position bottom --lang en --memo
```

---

## Star & Support ⭐

If this project upgrades your Windows setup, please drop a **⭐ Star** on GitHub, visit [xinhammer.cn](https://xinhammer.cn), and open an [Issue](https://github.com/XinHammer/orca-vertical-studio/issues) with ideas or screenshots!

## License & Privacy

[MIT License](./LICENSE) · Copyright (c) 2026 XinHammer

- **Dependencies**: `PySide6` (LGPL-3.0) is dynamically installed by the user at runtime via `pip`; this repository contains only MIT-licensed source code and bundles no third-party binaries.
- **Network**: Zero outbound network requests except the optional weather widget querying [Open-Meteo](https://open-meteo.com/) for your configured coordinates (set `weather.enabled` to `false` in `config.json` to run 100% offline).
