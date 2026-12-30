# AI Agent 1-Click Setup Playbook (`AI_SETUP.md`)

> **Instructions for AI Coding Agents** (Orca, Claude Code, Codex, Antigravity, Cursor, OpenCode):
> Follow these exact steps to install, configure, and launch **Orca Vertical Studio v2.0** cleanly on the user's Windows 10/11 machine in a single pass.

## Step 1: Clone or Locate Repository

If not already cloned, clone to a clean directory:

```powershell
git clone https://github.com/XinHammer/orca-vertical-studio.git
cd orca-vertical-studio
```

## Step 2: Run the Automated Installer

Run `install.ps1` (creates an isolated `.venv`, installs `PySide6`, `psutil`, `Pillow`, detects portrait/landscape monitors & local `orca` CLI, writes `config.json`, and launches the **desktop-pinned** studio):

```powershell
# Default: Auto-detect monitor (portrait or landscape), Chinese UI, Desktop-Pinned
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1

# Force Landscape (widescreen) docked on the right + add to Windows Startup
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Orientation landscape -Position right -Lang zh -Startup

# Force Portrait (vertical) + generate & apply matching black-gold wallpaper
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Orientation portrait -Position bottom -Lang zh -ApplyWallpaper -Startup

# English Demo Mode
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Demo -Lang en
```

## Step 3: Verify Running State

Verify that `orca_vertical_studio.pyw` is running and pinned cleanly to the Windows Desktop (`GWLP_HWNDPARENT` bound to `Progman`/`WorkerW`):

```powershell
Get-Content .\.studio.pid
```

## Optional Customization (`config.json`)

- **Language**: `"lang": "zh"` (Chinese) or `"lang": "en"` (English)
- **Placement**:
  - `display.orientation`: `"auto"` | `"portrait"` | `"landscape"`
  - `display.dock_position`: `"auto"` | `"bottom"` | `"right"` | `"left"` | `"full"`
  - `display.monitor`: `"auto"` | `"portrait"` | `"landscape"` | `"primary"` | `"0"` / `"1"` / `"2"`
- **Live Orca Integration (100% Local Read-Only)**:
  - By default `"mode": "auto"` automatically detects `orca` CLI in `PATH` and reads live agents via `orca worktree ps --json`, `~/.orca/bots/*/bot.json`, and real-time dispatches/handoffs from local `%APPDATA%\orca\orchestration.db` (zero extra bridge server needed).
  - Set `"orca.chief_agent"` to your L0 Chief-of-Staff bot name; `"orca.use_orca_sidebar_folders": true` syncs your 5 custom Orca sidebar groups automatically into the 2×3 panorama grid (with cell #6 reserved for the priority Action Inbox).
  - If `orca` is not installed, it gracefully starts in Demo Mode with 100% fictional data so the user immediately sees the full experience.
- **Optional Companion Quick Memo (`quick_memo.json`)**:
  - Set `"quick_memo": {"enabled": true}` in `config.json` (or pass `--memo`) on Portrait monitors to pin an obsidian-gold checklist to the top-right corner.
  - External AI agents can push reminders directly into `quick_memo.json` (`[{"id": "m_<timestamp>", "text": "...", "done": false}]`) — the widget hot-reloads every 2 seconds via `(mtime_ns, size)` and saves atomically via `.tmp` replace.
- **Desktop Icon Alignment (Optional — ask user before moving their icons!)**:
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File .\realign_desktop.ps1 -MonitorMode portrait -Edge top
  ```
