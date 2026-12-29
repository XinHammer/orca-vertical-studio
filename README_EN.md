<div align="center">

# Orca Vertical Studio

**Desktop-Pinned Windows 10/11 Command Studio for Portrait & Landscape Monitors**

Win32 Desktop-Pinned (survives `Win + D`) · Portrait & Landscape Adaptive · Semantic Hardware Rings · Animated Multi-Agent Org-Tree · 1-Click AI Install

[![GitHub Stars](https://img.shields.io/github/stars/XinHammer/orca-vertical-studio?style=for-the-badge&logo=github&color=3AA2FF&label=Star%20This%20Repo)](https://github.com/XinHammer/orca-vertical-studio/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](./LICENSE)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/XinHammer/orca-vertical-studio)

[简体中文](./README.md) · [English](./README_EN.md) · [AI 1-Click Setup Playbook](./AI_SETUP.md)

> **Enjoying this desktop command studio? Please hit the ⭐ Star button at the top right to support ongoing development!**

</div>

---

## 1-Click Install via Your AI Agent

Paste this single prompt into **Orca / Claude Code / Codex / Cursor / Antigravity**:

```text
Clone and install https://github.com/XinHammer/orca-vertical-studio following AI_SETUP.md: run install.ps1 to auto-detect my monitor orientation (portrait or landscape), install dependencies, generate config.json, and launch it pinned to my desktop. Connect to my local Orca agents if installed, otherwise launch Demo Mode in English (-Lang en).
```

---

## Previews

### Portrait Mode (Vertical Monitor · Desktop-Pinned Below Icons)
<p align="center">
  <img src="./assets/preview_portrait.png" alt="Portrait Preview" width="520" />
</p>

### Landscape Mode (Widescreen Monitor · Right-Docked 2-Column)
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
```

---

## Star & Support ⭐

If this project upgrades your Windows setup, please drop a **⭐ Star** on GitHub and feel free to open an [Issue](https://github.com/XinHammer/orca-vertical-studio/issues) with ideas or screenshots!

## License

[MIT](./LICENSE) © 2026 XinHammer
