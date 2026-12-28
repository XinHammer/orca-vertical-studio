# Orca Vertical Studio

**A desktop-pinned, zero-scroll Windows 10/11 Command Studio for Portrait & Landscape monitors — featuring 1-click AI installation, bilingual UI (中文 / English), semantic hardware ring gauges, per-monitor black-gold wallpapers, icon auto-alignment, and an animated multi-agent AI Employee Studio floor.**

[简体中文](./README_CN.md) · [English](./README.md) · [AI 1-Click Setup Playbook](./AI_SETUP.md)

---

## 1-Click Install via Your AI Agent

Paste this single prompt into **Orca / Claude Code / Codex / Cursor / Antigravity** — your AI will automatically detect your monitors (portrait or landscape), set up an isolated `.venv`, configure `config.json`, and launch it **pinned directly to your Windows desktop**:

```text
Clone and install https://github.com/spiderXW/orca-vertical-studio following AI_SETUP.md: run install.ps1 to auto-detect my monitor orientation (portrait or landscape), install dependencies, generate config.json, and launch it pinned to my desktop. Connect to my local Orca agents if installed, otherwise launch Demo Mode.
```

---

## Previews

### Portrait Mode (Vertical Monitor · Desktop-Pinned Below Icons)
<p align="center">
  <img src="./assets/preview_portrait.png" alt="Portrait Preview (EN)" width="460" />
  <img src="./assets/preview_portrait_zh.png" alt="Portrait Preview (ZH)" width="460" />
</p>

### Landscape Mode (Widescreen Monitor · Right-Docked 2-Column)
<p align="center">
  <img src="./assets/preview_landscape.png" alt="Landscape Preview (EN)" width="840" />
</p>

---

## Highlights

- **Desktop-Pinned by Default (True Native Desktop Layer)**
  - Binds cleanly to the Windows Desktop host (`GWLP_HWNDPARENT` + 1-second self-healing watchdog): stays glued right above your wallpaper even on `Win + D` or desktop clicks, stays out of the taskbar & `Alt+Tab`, and yields gracefully whenever you open normal app windows.
  - Locks 1:1 physical pixel rendering so mixed-DPI multi-monitor setups (e.g., 125% primary + 100% side monitor) render razor-sharp with zero edge clipping.
- **Adaptive Portrait & Landscape + Flexible Placement**
  - **Portrait**: 50/50 vertical stack (`bottom` below desktop icon rows, or `full`).
  - **Landscape**: 2-column widescreen layout (`right`, `left`, `bottom`, or `full`) on any monitor (`--monitor 0/1/2`).
  - **Zero scrollbars**: active progress, live peer collaborations, and all 4 department org-trees visible at a glance.
- **Zero-Bridge Native Orca Discovery + Built-in ZH/EN Demo Mode**
  - Automatically discovers local `orca` CLI (`orca worktree ps --json` + `~/.orca/bots/*/bot.json`) with **1-click direct chat focus** (`orca bot chats open --focus`) — no extra server needed.
  - Automatically falls back to rich **Chinese (`--lang zh`)** or **English (`--lang en`)** Demo Mode if Orca is not installed.
- **Semantic Hardware Rings & Multi-Agent Org-Tree**
  - **Green / Amber / Red** circular gauges for RAM Free, CPU Load, NVIDIA GPU VRAM/Temp (graceful fallback without NVIDIA GPU), and Disk Free.
  - **Working (Icy Blue)** animated orbiting ring + floating avatar + shimmer bar; **Needs You** escalates from Amber to **Red Alert** after 3 minutes; **Live Collab** flowing arrows; **2×2 Department Studios** with Leader badges & org-tree brackets.

---

## Manual 1-Click Install (PowerShell)

```powershell
git clone https://github.com/spiderXW/orca-vertical-studio.git
cd orca-vertical-studio

# Auto-detects monitor orientation & Orca CLI, creates .venv, launches Desktop-Pinned
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Lang en

# Optional flags:
# Landscape right-docked + Windows Startup auto-launch:
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Orientation landscape -Position right -Lang en -Startup

# Portrait + matching per-monitor black-gold wallpaper + Startup:
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Orientation portrait -Position bottom -Lang en -ApplyWallpaper -Startup
```

---

## License

[MIT](./LICENSE) © 2026 spiderXW
