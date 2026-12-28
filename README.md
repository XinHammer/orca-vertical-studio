# Orca Vertical Studio

**A lightweight, zero-scroll Windows 10/11 Desktop Command Studio for Portrait & Landscape monitors — combining per-monitor wallpapers, automatic desktop icon alignment, semantic hardware ring gauges, and an animated multi-agent AI Employee Studio floor.**

[简体中文](./README_CN.md) · [English](./README.md)

---

## Previews

### Portrait Mode (Vertical Monitor · e.g. 1080×1920)
<p align="center">
  <img src="./assets/preview_portrait.png" alt="Orca Vertical Studio Portrait Preview" width="520" />
</p>

### Landscape Mode (Widescreen Monitor · e.g. 1920×1080 / 2560×1440)
<p align="center">
  <img src="./assets/preview_landscape.png" alt="Orca Vertical Studio Landscape Preview" width="840" />
</p>

---

## Features

- **Portrait & Landscape Adaptive Layout + Flexible Placement**
  - Automatically adapts to vertical monitors (`bottom` / `full`) and horizontal monitors (`right` / `left` / `bottom` / `full`), keeping your desktop icons accessible on the free edge.
  - Zero scrollbars: all active agents, live collaborations, and all 4 department org-trees remain visible at a single glance.
- **Win32 Desktop Pinning & Mixed-DPI 1:1 Sharpness**
  - Pins cleanly to the Windows Desktop host (`GWLP_HWNDPARENT` + self-healing guard) so it **never disappears behind the wallpaper** on `Win + D` or desktop clicks, while normal application windows still cover it naturally.
  - Locks 1:1 physical pixel rendering so mixed-DPI multi-monitor setups (e.g., 125% primary + 100% side monitor) render with zero right-edge clipping.
- **Semantic Hardware Ring Gauges**
  - Smooth anti-aliased circular gauges for **RAM Free**, **CPU Load**, **NVIDIA GPU VRAM & Temp** (graceful fallback without NVIDIA GPU), and **Disk Free**, automatically color-coded **Green (healthy) / Amber (caution) / Red (low)**.
- **Animated AI Employee Studio Floor**
  - **Working**: Icy-blue orbiting ring, subtle floating avatar, breathing indicator, and flowing bottom shimmer bar.
  - **Needs You (Escalating SLA)**: Warm amber within the first 3 minutes, automatically escalates to **Red Urgent Alert** once overdue (`overdue_alert_minutes`).
  - **Live Collaboration Ribbon**: Detects peer-to-peer agent handoffs and visualizes active flows (`Agent A ──▶ Agent B`).
  - **Department Org-Tree Studios**: 2×2 department rooms with top-tier **Leader/Coordinator** badges, org-tree brackets, and 2-row team desks.
  - **1-Click Direct Jump to Orca**: Clicking any agent card, desk, or collaboration chip focuses that exact agent's active chat inside Orca (`orca bot chats open --focus`).
- **Per-Monitor Black-Gold Wallpaper & Desktop Icon Aligner**
  - `generate_wallpaper.py` generates matching obsidian black-gold gradient wallpapers for both portrait and landscape resolutions.
  - `apply_wallpaper.ps1` applies the wallpaper exclusively to your chosen monitor via Windows `IDesktopWallpaper` COM API.
  - `realign_desktop.ps1` snaps desktop icons cleanly into your configured bays.

---

## Quick Start (Zero-Dependency Demo Mode)

Works immediately on any Windows 10/11 PC — no Orca installation required to preview!

```bash
git clone https://github.com/spiderXW/orca-vertical-studio.git
cd orca-vertical-studio
pip install -r requirements.txt

# Launch Demo Mode (auto-detects portrait or landscape monitor)
python orca_vertical_studio.pyw --demo
```

Or double-click `start_demo.bat`.

### Orientation & Placement CLI Options

```bash
# Vertical monitor, docked below top desktop icon rows
python orca_vertical_studio.pyw --demo --orientation portrait --position bottom

# Widescreen monitor, docked on the right (leaves left edge for icons)
python orca_vertical_studio.pyw --demo --orientation landscape --position right

# Widescreen monitor, docked on the left / bottom / full screen
python orca_vertical_studio.pyw --demo --orientation landscape --position left
python orca_vertical_studio.pyw --demo --orientation landscape --position bottom
python orca_vertical_studio.pyw --demo --orientation landscape --position full

# Target a specific monitor index (0, 1, 2...)
python orca_vertical_studio.pyw --demo --monitor 0
```

---

## Connect to Live Orca Multi-Agent Runtime

1. Copy `config.example.json` to `config.json` (`config.json` is gitignored so your personal setup stays private).
2. Set `"mode": "orca"` and configure:
   - `orca.status_api`: Local status endpoint returning `{ "employees": [...] }` (compatible with Orca monitor bridges).
   - `orca.orca_cli`: Path to `orca` CLI (defaults to `"orca"` in `PATH`) for 1-click chat focus.
   - `orca.avatars_dir`: Optional folder containing `<BotName>.png/.jpg` custom portraits.
   - `departments`: Your custom team names, member mappings, and leaders.
3. Run `start_studio.bat` (or add a shortcut to `shell:startup` for auto-launch at Windows login).

---

## Optional: Per-Monitor Wallpaper & Icon Alignment

```powershell
# 1. Generate a portrait (1080x1920) or landscape (2560x1440) wallpaper
python generate_wallpaper.py --orientation portrait --width 1080 --height 1920
# python generate_wallpaper.py --orientation landscape --width 2560 --height 1440

# 2. Apply exclusively to your portrait or landscape monitor
powershell -ExecutionPolicy Bypass -File .\apply_wallpaper.ps1 -WallpaperPath .\generated_wallpaper_portrait.png -MonitorMode portrait

# 3. Align desktop icons into your configured bays
powershell -ExecutionPolicy Bypass -File .\realign_desktop.ps1 -MonitorMode portrait -Edge top
```

---

## License

[MIT](./LICENSE) © 2026 spiderXW
