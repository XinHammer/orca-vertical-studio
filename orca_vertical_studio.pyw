"""
Orca Vertical Studio — Open-Source Windows Adaptive Multi-Agent & Hardware Desktop Command Center
Supports both Portrait (vertical) and Landscape (horizontal) monitors with flexible placement
(bottom / right / left / full), Win32 desktop pinning, mixed-DPI 1:1 sharpness, Green/Yellow/Red
semantic hardware rings, and an animated 2x2 org-tree AI Employee Studio Floor.
"""
import argparse
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

# 1:1 physical pixels on mixed-DPI multi-monitor Windows setups (prevents right-edge clipping)
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '0'
os.environ['QT_AUTO_SCREEN_SCALE_FACTOR'] = '0'
os.environ['QT_SCALE_FACTOR'] = '1'

try:
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    pass

import psutil
from PIL import Image
from PySide6.QtCore import Qt, QTimer, Signal, QObject, QRectF, QPointF
from PySide6.QtGui import (
    QPixmap, QPainter, QPainterPath, QColor, QFont, QCursor, QPen, QBrush,
    QLinearGradient
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QFrame, QSizePolicy
)

BASE_DIR = Path(__file__).resolve().parent
PID_FILE = BASE_DIR / '.studio.pid'


def load_config(config_path=None):
    candidates = [Path(config_path)] if config_path else [BASE_DIR / 'config.json', BASE_DIR / 'config.example.json']
    for p in candidates:
        if p.exists():
            try:
                return json.loads(p.read_text(encoding='utf-8'))
            except Exception:
                pass
    return {
        'mode': 'demo',
        'display': {'monitor': 'auto', 'orientation': 'auto', 'dock_position': 'auto', 'margin_x': 22, 'margin_y': 14, 'top_icon_rows': 3},
        'hardware': {'primary_disk': 'C:', 'secondary_disk': '', 'show_gpu': True},
        'weather': {'enabled': False, 'city': 'Local'},
        'orca': {'status_api': 'http://127.0.0.1:8790/api/status', 'orca_cli': 'orca', 'avatars_dir': '', 'overdue_alert_minutes': 3},
        'departments': [
            {'name': 'Core Studio', 'short': 'Core', 'members': ['Atlas', 'Pixel', 'Cipher', 'Vector', 'Pulse', 'Prism'], 'leaders': [{'name': 'Atlas', 'role': 'Lead'}, {'name': 'Pixel', 'role': 'Design'}]},
            {'name': 'Productivity', 'short': 'Tools', 'members': ['Relay', 'Scribe', 'Tidy', 'Sync', 'Vault', 'Echo'], 'leaders': [{'name': 'Relay', 'role': 'Coord'}, {'name': 'Tidy', 'role': 'Ops'}]},
            {'name': 'Research Lab', 'short': 'Research', 'members': ['Kepler', 'Mentor', 'Draft', 'Review'], 'leaders': [{'name': 'Kepler', 'role': 'PI'}, {'name': 'Mentor', 'role': 'Advisor'}]},
            {'name': 'Ventures', 'short': 'Ventures', 'members': ['Forge', 'Studio', 'Growth'], 'leaders': [{'name': 'Forge', 'role': 'Lead'}]},
        ],
    }


def ensure_single_instance():
    if PID_FILE.exists():
        try:
            old_pid = int(PID_FILE.read_text().strip())
            if old_pid != os.getpid() and psutil.pid_exists(old_pid):
                p = psutil.Process(old_pid)
                if 'python' in p.name().lower():
                    p.terminate()
                    try:
                        p.wait(timeout=1.5)
                    except Exception:
                        p.kill()
        except Exception:
            pass
    try:
        PID_FILE.write_text(str(os.getpid()))
    except Exception:
        pass


def enumerate_monitors():
    """Return list of dicts with physical bounds & work area for every display."""
    user32 = ctypes.windll.user32
    mons = []

    class RECT(ctypes.Structure):
        _fields_ = [('left', ctypes.c_long), ('top', ctypes.c_long), ('right', ctypes.c_long), ('bottom', ctypes.c_long)]

    class MONITORINFO(ctypes.Structure):
        _fields_ = [('cbSize', ctypes.c_ulong), ('rcMonitor', RECT), ('rcWork', RECT), ('dwFlags', ctypes.c_ulong)]

    PROC = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(RECT), ctypes.c_longlong)

    def cb(hMon, hdc, lprc, dwData):
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hMon, ctypes.byref(mi))
        r, w = mi.rcMonitor, mi.rcWork
        mons.append({
            'x': r.left, 'y': r.top, 'w': r.right - r.left, 'h': r.bottom - r.top,
            'wx': w.left, 'wy': w.top, 'ww': w.right - w.left, 'wh': w.bottom - w.top,
            'primary': bool(mi.dwFlags & 1),
            'portrait': (r.bottom - r.top) > (r.right - r.left),
        })
        return 1

    user32.EnumDisplayMonitors(0, 0, PROC(cb), 0)
    if not mons:
        mons.append({'x': 0, 'y': 0, 'w': 1920, 'h': 1080, 'wx': 0, 'wy': 0, 'ww': 1920, 'wh': 1040, 'primary': True, 'portrait': False})
    return mons


def select_monitor(monitor_spec, orientation_spec):
    mons = enumerate_monitors()
    spec = str(monitor_spec or 'auto').lower()
    if spec.isdigit():
        idx = int(spec)
        if 0 <= idx < len(mons):
            return mons[idx]
    if spec == 'portrait' or (spec == 'auto' and orientation_spec == 'portrait'):
        for m in mons:
            if m['portrait']:
                return m
    if spec == 'landscape' or (spec == 'auto' and orientation_spec == 'landscape'):
        for m in mons:
            if not m['portrait']:
                return m
    if spec == 'primary':
        for m in mons:
            if m['primary']:
                return m
    # Auto default: prefer portrait monitor if present, otherwise primary landscape monitor
    for m in mons:
        if m['portrait']:
            return m
    for m in mons:
        if m['primary']:
            return m
    return mons[0]


def compute_geometry(mon, disp_cfg, orient_override=None, pos_override=None):
    """Compute exact (x, y, w, h, resolved_orientation) for Portrait or Landscape + placement."""
    mx = int(disp_cfg.get('margin_x', 22))
    my = int(disp_cfg.get('margin_y', 14))
    top_rows = int(disp_cfg.get('top_icon_rows', 3))

    orient = (orient_override or disp_cfg.get('orientation') or 'auto').lower()
    if orient == 'auto':
        orient = 'portrait' if mon['portrait'] else 'landscape'

    pos = (pos_override or disp_cfg.get('dock_position') or 'auto').lower()
    if pos == 'auto':
        pos = 'bottom' if orient == 'portrait' else 'right'

    wx, wy, ww, wh = mon['wx'], mon['wy'], mon['ww'], mon['wh']

    if orient == 'portrait':
        w = max(860, ww - 2 * mx)
        if pos == 'full':
            y = wy + my
            h = max(1100, wh - 2 * my)
        else:
            # Leave clean top area for desktop icon rows
            top_pad = top_rows * 98 + 4
            y = wy + top_pad
            h = max(1000, wh - top_pad - my)
        x = wx + (ww - w) // 2
        return x, y, w, h, 'portrait'
    else:
        # Landscape placement modes: right (leaves left dock for icons), left, bottom, full
        w_ratio = float(disp_cfg.get('landscape_width_ratio', 0.80))
        h_ratio = float(disp_cfg.get('landscape_height_ratio', 0.90))
        if pos == 'full':
            w = max(1280, min(2200, ww - 2 * mx))
            h = max(760, min(1240, wh - 2 * my))
            x = wx + (ww - w) // 2
            y = wy + (wh - h) // 2
        elif pos == 'left':
            w = max(1240, min(1860, ww - 2 * mx, int(ww * w_ratio)))
            h = max(760, min(1040, wh - 2 * my, int(wh * h_ratio)))
            x = wx + mx
            y = wy + (wh - h) // 2
        elif pos == 'bottom':
            w = max(1280, min(2040, ww - 2 * mx, int(ww * 0.90)))
            h = max(720, min(980, wh - 2 * my, int(wh * 0.78)))
            x = wx + (ww - w) // 2
            y = wy + wh - h - my
        else:  # 'right' (default landscape placement: clean left edge for desktop icons!)
            w = max(1240, min(1860, ww - 2 * mx, int(ww * w_ratio)))
            h = max(760, min(1040, wh - 2 * my, int(wh * h_ratio)))
            x = wx + ww - w - mx
            y = wy + (wh - h) // 2
        return x, y, w, h, 'landscape'


def find_desktop_owner_hwnd():
    """Find Progman/WorkerW hosting SHELLDLL_DefView so panel stays pinned above wallpaper even on Win+D."""
    user32 = ctypes.windll.user32
    progman = user32.FindWindowW('Progman', None)
    if progman and user32.FindWindowExW(progman, 0, 'SHELLDLL_DefView', None):
        return progman
    worker = 0
    while True:
        worker = user32.FindWindowExW(0, worker, 'WorkerW', None)
        if not worker:
            break
        if user32.FindWindowExW(worker, 0, 'SHELLDLL_DefView', None):
            return worker
    return progman


def apply_desktop_widget_style(hwnd):
    user32 = ctypes.windll.user32
    set_long_ptr = getattr(user32, 'SetWindowLongPtrW', user32.SetWindowLongW)
    set_long_ptr.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    set_long_ptr.restype = ctypes.c_void_p

    ex = user32.GetWindowLongW(hwnd, -20)
    ex = (ex | 0x00000080) & ~0x00040000 & ~0x08000000
    user32.SetWindowLongW(hwnd, -20, ex)

    owner = find_desktop_owner_hwnd()
    if owner:
        set_long_ptr(ctypes.c_void_p(hwnd), -8, ctypes.c_void_p(owner))

    user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0020)


def bring_orca_to_front():
    user32 = ctypes.windll.user32
    EnumWindowsProc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    found = []

    def cb(hwnd, lparam):
        if user32.IsWindowVisible(hwnd):
            ln = user32.GetWindowTextLengthW(hwnd)
            if ln > 0:
                buf = ctypes.create_unicode_buffer(ln + 1)
                user32.GetWindowTextW(hwnd, buf, ln + 1)
                t = buf.value
                if t == 'Orca' or t.endswith('— Orca') or 'Orca' in t:
                    found.append(hwnd)
        return True

    user32.EnumWindows(EnumWindowsProc(cb), 0)
    if found:
        if user32.IsIconic(found[0]):
            user32.ShowWindow(found[0], 9)
        user32.SetForegroundWindow(found[0])
        return True
    return False


_bot_chat_cache = {}


def focus_bot_in_orca(bot_name, orca_cli='orca', demo_mode=False, on_status=None):
    if demo_mode:
        if on_status:
            on_status(f'Demo Mode: would jump directly to [{bot_name}] chat in Orca')
        return

    def run():
        if on_status:
            on_status(f'Focusing [{bot_name}] in Orca...')
        chat_id = _bot_chat_cache.get(bot_name)
        try:
            if not chat_id:
                r = subprocess.run(
                    [orca_cli, 'bot', 'chats', '--bot', bot_name, '--json'],
                    capture_output=True, text=True, encoding='utf-8', errors='replace',
                    timeout=5, creationflags=0x08000000
                )
                if r.returncode == 0 and r.stdout.strip():
                    chats = (json.loads(r.stdout).get('result') or {}).get('chats') or []
                    open_c = [c for c in chats if not c.get('closed')]
                    pick = next((c for c in open_c if c.get('home')), None)
                    if not pick and open_c:
                        pick = sorted(open_c, key=lambda x: -(x.get('lastActivityAt') or 0))[0]
                    if pick and pick.get('id'):
                        chat_id = pick['id']
                        _bot_chat_cache[bot_name] = chat_id
            if chat_id:
                r2 = subprocess.run(
                    [orca_cli, 'bot', 'chats', 'open', chat_id, '--bot', bot_name, '--focus'],
                    capture_output=True, text=True, encoding='utf-8', errors='replace',
                    timeout=5, creationflags=0x08000000
                )
                if r2.returncode == 0:
                    bring_orca_to_front()
                    if on_status:
                        on_status(f'Switched to [{bot_name}]')
                    return
                _bot_chat_cache.pop(bot_name, None)
            subprocess.Popen([orca_cli, 'open', '--new-window', '--bot', bot_name], creationflags=0x08000000)
        except Exception:
            bring_orca_to_front()

    threading.Thread(target=run, daemon=True).start()


def clean_summary(raw, limit=88):
    s = (raw or '').replace('\n', ' ').strip()
    if not s:
        return 'Standing by at workstation'
    if 'ORCASESSIONID' in s or 'From: ORCA' in s or '────' in s:
        m = re.search(r'Subject:\s*([^\n─]+)', raw or '')
        s = ('Collab: ' + m.group(1).strip()) if (m and m.group(1).strip()) else 'Handling peer agent handoff...'
    s = re.sub(r'[#*`]+', '', s)
    s = re.sub(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]+', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return (s[:limit - 1] + '…') if len(s) > limit else (s or 'Working on active task')


def get_needs_overdue_mins(emp):
    if emp.get('status') != 'needs_you':
        return 0.0
    ts = emp.get('last_ts')
    if not ts:
        return 0.0
    ts_ms = ts * 1000.0 if ts < 1e12 else float(ts)
    return max(0.0, (time.time() * 1000.0 - ts_ms) / 60000.0)


def build_demo_payload():
    """Purely fictional sample multi-agent data for zero-dependency Demo Mode & clean GitHub previews."""
    now_ms = int(time.time() * 1000)
    return {
        'weather_city': 'San Francisco',
        'weather_temp': 16.4,
        'weather_name': 'Clear',
        'employees': [
            # Overdue >3m -> RED ALERT
            {'bot': 'Atlas', 'status': 'needs_you', 'last_ts': now_ms - 5 * 60000, 'rel_time': '5m ago',
             'summary': 'Waiting for approval: Release v2.4 desktop build and publish changelog to GitHub'},
            # Fresh <3m -> AMBER
            {'bot': 'Relay', 'status': 'needs_you', 'last_ts': now_ms - 1 * 60000, 'rel_time': '1m ago',
             'summary': 'Waiting for approval: Archive 14 GB of stale build caches from secondary SSD'},
            # Working -> ICY BLUE + Live Collaboration Links!
            {'bot': 'Pixel', 'status': 'working', 'last_ts': now_ms - 20000, 'rel_time': 'just now',
             'summary': 'Refining black-gold glass tokens and verifying dark contrast across 8 UI states with Scribe'},
            {'bot': 'Scribe', 'status': 'working', 'last_ts': now_ms - 90000, 'rel_time': '1m ago',
             'summary': 'Dispatched updated spec checklist to Pixel and compiling native desktop package (.exe)'},
            {'bot': 'Cipher', 'status': 'working', 'last_ts': now_ms - 120000, 'rel_time': '2m ago',
             'summary': 'Running automated regression suite and mixed-DPI layout tests assigned by Atlas'},
            {'bot': 'Forge', 'status': 'working', 'last_ts': now_ms - 240000, 'rel_time': '4m ago',
             'summary': 'Rendering 4K product trailer preview and packaging portrait + landscape release assets'},
            # Just Finished -> EMERALD GREEN
            {'bot': 'Tidy', 'status': 'done_unread', 'last_ts': now_ms - 180000, 'rel_time': '3m ago',
             'summary': 'Organized 29 desktop shortcuts into 3 compact rows and verified 0 broken symlinks'},
            {'bot': 'Kepler', 'status': 'done_unread', 'last_ts': now_ms - 420000, 'rel_time': '7m ago',
             'summary': 'Finished benchmark ablation table (12 runs green) and exported publication-ready charts'},
            # Resting -> CALM DIMMED
            {'bot': 'Vector', 'status': 'idle', 'last_ts': now_ms - 25 * 60000, 'rel_time': '25m ago', 'summary': 'Exported crisp monochrome vector icons'},
            {'bot': 'Pulse',  'status': 'idle', 'last_ts': now_ms - 32 * 60000, 'rel_time': '32m ago', 'summary': 'All uptime checks green (99.98%)'},
            {'bot': 'Prism',  'status': 'idle', 'last_ts': now_ms - 41 * 60000, 'rel_time': '41m ago', 'summary': 'Color contrast audit passed AA/AAA'},
            {'bot': 'Orbit',  'status': 'idle', 'last_ts': now_ms - 55 * 60000, 'rel_time': '55m ago', 'summary': 'Synced release branch metadata'},
            {'bot': 'Lumen',  'status': 'idle', 'last_ts': now_ms - 70 * 60000, 'rel_time': '1h ago',  'summary': 'Drafted bilingual README guide'},
            {'bot': 'Sync',   'status': 'idle', 'last_ts': now_ms - 48 * 60000, 'rel_time': '48m ago', 'summary': 'Backed up workspace snapshots'},
            {'bot': 'Vault',  'status': 'idle', 'last_ts': now_ms - 65 * 60000, 'rel_time': '1h ago',  'summary': 'Zero secrets detected in pre-push scan'},
            {'bot': 'Echo',   'status': 'idle', 'last_ts': now_ms - 90 * 60000, 'rel_time': '1h ago',  'summary': 'Summarized weekly digest'},
            {'bot': 'Mentor', 'status': 'idle', 'last_ts': now_ms - 80 * 60000, 'rel_time': '1h ago',  'summary': 'Reviewed methodology section'},
            {'bot': 'Draft',  'status': 'idle', 'last_ts': now_ms - 110 * 60000, 'rel_time': '2h ago', 'summary': 'Polished introduction figures'},
            {'bot': 'Review', 'status': 'idle', 'last_ts': now_ms - 140 * 60000, 'rel_time': '2h ago', 'summary': 'Verified bibliography citations'},
            {'bot': 'Studio', 'status': 'idle', 'last_ts': now_ms - 95 * 60000, 'rel_time': '1h ago',  'summary': 'Prepared demo video captions'},
            {'bot': 'Growth', 'status': 'idle', 'last_ts': now_ms - 130 * 60000, 'rel_time': '2h ago', 'summary': 'Prepared GitHub release notes'},
        ],
    }


def extract_live_collaborations(emps):
    all_names = sorted({e.get('bot', '') for e in emps if len(e.get('bot', '')) >= 2}, key=len, reverse=True)
    emp_map = {e.get('bot', ''): e for e in emps}
    links, seen, partner_map = [], set(), {}

    for e in emps:
        me = e.get('bot', '')
        blob = (e.get('summary') or '') + ' ' + (e.get('full_message') or '')[:240]
        me_live = e.get('status') in ('working', 'needs_you', 'done_unread')
        for other in all_names:
            if other == me or other not in blob:
                continue
            pair = tuple(sorted((me, other)))
            if pair in seen:
                continue
            seen.add(pair)
            other_live = (emp_map.get(other) or {}).get('status') in ('working', 'needs_you', 'done_unread')
            if any(k in blob.lower() for k in ('assigned by', 'from ', '来自', '按', '收到')):
                src, dst = other, me
            else:
                src, dst = me, other
            is_live = me_live or other_live
            links.append((src, dst, 'Active' if is_live else 'Recent', is_live))
            partner_map.setdefault(me, f'⇄ {other}')
            partner_map.setdefault(other, f'⇄ {me}')
            break

    links.sort(key=lambda x: (0 if x[3] else 1))
    return links[:3], partner_map


# ==================== AVATAR GENERATOR (CLEAN INITIALS + OPTIONAL CUSTOM PORTRAITS) ====================
_avatar_cache = {}
_PALETTE = ['#2563EB', '#0EA5E9', '#10B981', '#8B5CF6', '#D97706', '#EC4899', '#14B8A6', '#6366F1']


def get_circle_pixmap(bot_name, fallback_path, avatars_dir, size, dimmed=False):
    key = (bot_name, fallback_path or '', avatars_dir or '', size, dimmed)
    if key in _avatar_cache:
        return _avatar_cache[key]

    src = None
    if avatars_dir and os.path.isdir(avatars_dir):
        for ext in ('.png', '.jpg', '.jpeg', '.webp'):
            cand = os.path.join(avatars_dir, f'{bot_name}{ext}')
            if os.path.exists(cand):
                src = cand
                break
    if not src and fallback_path and os.path.exists(fallback_path):
        src = fallback_path

    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    if dimmed:
        p.setOpacity(0.54)

    clip = QPainterPath()
    clip.addEllipse(0, 0, size, size)
    p.setClipPath(clip)

    loaded = False
    if src:
        try:
            im = Image.open(src).convert('RGBA')
            w, h = im.size
            m = min(w, h)
            im = im.crop(((w - m)//2, (h - m)//2, (w + m)//2, (h + m)//2)).resize((size, size), Image.Resampling.LANCZOS)
            from PIL.ImageQt import ImageQt
            p.drawPixmap(0, 0, QPixmap.fromImage(ImageQt(im)))
            loaded = True
        except Exception:
            pass

    if not loaded:
        # Clean deterministic gradient monogram avatar (gorgeous out-of-the-box without external files!)
        col_hex = _PALETTE[sum(ord(c) for c in (bot_name or 'A')) % len(_PALETTE)]
        base = QColor(col_hex)
        g = QLinearGradient(0, 0, size, size)
        g.setColorAt(0.0, base.lighter(115))
        g.setColorAt(1.0, base.darker(155))
        p.fillRect(0, 0, size, size, QBrush(g))
        p.setPen(QColor('#F8FAFC'))
        f = QFont('Segoe UI Variable Display')
        f.setPixelSize(max(12, int(size * 0.40)))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        initials = (bot_name or '?')[:2].upper() if (bot_name and bot_name[0].isascii()) else (bot_name or '?')[:2]
        p.drawText(0, 0, size, size, Qt.AlignCenter, initials)

    p.end()
    _avatar_cache[key] = pm
    return pm


# ==================== BLACK-GOLD GLASS CARD ====================
class ObsidianGlassCard(QFrame):
    def __init__(self, radius=12, parent=None):
        super().__init__(parent)
        self._r = radius

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, self._r, self._r)

        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0,  QColor('#1C1A17'))
        grad.setColorAt(0.22, QColor('#15161A'))
        grad.setColorAt(1.0,  QColor('#111216'))
        p.fillPath(path, QBrush(grad))
        p.setPen(QPen(QColor(243, 208, 120, 30), 1.0))
        p.drawPath(path)

        beam = QLinearGradient(self._r, 0, w - self._r, 0)
        beam.setColorAt(0.0, QColor(248, 224, 154, 0))
        beam.setColorAt(0.5, QColor(248, 224, 154, 72))
        beam.setColorAt(1.0, QColor(248, 224, 154, 0))
        p.setPen(QPen(QBrush(beam), 1.0))
        p.drawLine(QPointF(self._r, 1.2), QPointF(w - self._r, 1.2))
        p.end()


# ==================== SEMANTIC GREEN/YELLOW/RED HARDWARE RING ====================
class SemanticRingGauge(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setFixedHeight(66)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.title = title
        self.target_ratio = 0.0
        self.cur_ratio = 0.0
        self.hero_text = '--'
        self.sub_text = ''
        self.mode = 'free'

    def set_data(self, ratio, hero_text, sub_text, mode='free', instant=False):
        self.target_ratio = max(0.0, min(1.0, float(ratio)))
        if instant:
            self.cur_ratio = self.target_ratio
        self.hero_text = hero_text
        self.sub_text = sub_text
        self.mode = mode
        self.update()

    def _health_color(self):
        if self.mode == 'free':
            if self.target_ratio < 0.20: return QColor('#EF4444')
            if self.target_ratio < 0.35: return QColor('#F59E0B')
            return QColor('#22C55E')
        else:
            if self.target_ratio > 0.80: return QColor('#EF4444')
            if self.target_ratio > 0.55: return QColor('#F59E0B')
            return QColor('#22C55E')

    def tick_ease(self):
        diff = self.target_ratio - self.cur_ratio
        if abs(diff) > 0.002:
            self.cur_ratio += diff * 0.22
            self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        cx, cy, rad, stroke = 31, self.height() // 2, 24.0, 5.2
        rect = QRectF(cx - rad, cy - rad, rad * 2, rad * 2)
        p.setPen(QPen(QColor('#232429'), stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, 0, 360 * 16)

        span = -int(round(self.cur_ratio * 360 * 16))
        if abs(span) > 4:
            p.setPen(QPen(self._health_color(), stroke, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 90 * 16, span)

        f_in = QFont('Cascadia Mono'); f_in.setPixelSize(12); f_in.setWeight(QFont.DemiBold)
        p.setFont(f_in); p.setPen(QColor('#F2F4F8'))
        p.drawText(rect, Qt.AlignCenter, f'{int(round(self.cur_ratio * 100))}%')

        rx, rw = 66, self.width() - 68
        f_t = QFont('Segoe UI'); f_t.setPixelSize(12); p.setFont(f_t); p.setPen(QColor('#9BA3B0'))
        p.drawText(QRectF(rx, 3, rw, 17), Qt.AlignLeft | Qt.AlignVCenter, self.title)

        f_h = QFont('Cascadia Mono'); f_h.setPixelSize(17); f_h.setWeight(QFont.DemiBold)
        p.setFont(f_h); p.setPen(QColor('#F2F4F8'))
        p.drawText(QRectF(rx, 21, rw, 23), Qt.AlignLeft | Qt.AlignVCenter, self.hero_text)

        f_s = QFont('Segoe UI'); f_s.setPixelSize(12); p.setFont(f_s); p.setPen(QColor('#747C8A'))
        p.drawText(QRectF(rx, 45, rw, 17), Qt.AlignLeft | Qt.AlignVCenter, self.sub_text)
        p.end()


# ==================== ANIMATED AI WORKSTATION PROGRESS CARD ====================
class ActiveProgressCard(QWidget):
    def __init__(self, emp, dept_short, avatars_dir, overdue_mins_threshold=3.0, card_h=120, collab_tag='', phase_offset=0.0, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.collab_tag = collab_tag
        self.phase_offset = phase_offset
        self.on_click_bot = on_click_bot
        self.hovered = False
        self.t = 0.0
        self.setFixedHeight(card_h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(QCursor(Qt.PointingHandCursor))

        self.bot = emp.get('bot', 'Agent')
        self.dept = dept_short
        self.status = emp.get('status', 'idle')
        self.stuck = bool(emp.get('stuck'))
        self.overdue_mins = get_needs_overdue_mins(emp)
        self.is_overdue = (self.status == 'needs_you' and self.overdue_mins >= overdue_mins_threshold)
        self.rel_time = emp.get('rel_time', '')
        self.summary = clean_summary(emp.get('summary') or '', limit=92)
        self.pm = get_circle_pixmap(self.bot, emp.get('avatar_path'), avatars_dir, 50, dimmed=False)

    def set_time(self, t):
        if self.status == 'working' or self.is_overdue or self.stuck:
            self.t = t
            self.update()

    def enterEvent(self, e): self.hovered = True; self.update()
    def leaveEvent(self, e): self.hovered = False; self.update()
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.on_click_bot:
            self.on_click_bot(self.bot)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)

        w, h = self.width(), self.height()
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)

        bg_grad = QLinearGradient(0, 0, w * 0.45, h)
        if self.stuck or self.is_overdue:
            bg_grad.setColorAt(0.0, QColor('#36171B' if not self.hovered else '#441C21'))
            bg_grad.setColorAt(1.0, QColor('#1A1316'))
            bd = QColor(239, 68, 68, 160 if not self.hovered else 215)
            accent = QColor('#EF4444')
            badge_txt = 'Stuck' if self.stuck else f'Urgent {int(self.overdue_mins)}m'
        elif self.status == 'needs_you':
            bg_grad.setColorAt(0.0, QColor('#332411' if not self.hovered else '#402D15'))
            bg_grad.setColorAt(1.0, QColor('#1A1713'))
            bd = QColor(245, 158, 11, 130)
            accent = QColor('#F59E0B')
            badge_txt = 'Needs You'
        elif self.status == 'working':
            bg_grad.setColorAt(0.0, QColor('#172536' if not self.hovered else '#1D3046'))
            bg_grad.setColorAt(0.65, QColor('#151B24' if not self.hovered else '#1B232F'))
            bg_grad.setColorAt(1.0, QColor('#14161B'))
            bd = QColor(58, 162, 255, 96 if not self.hovered else 155)
            accent = QColor('#3AA2FF')
            badge_txt = 'Working'
        elif self.status == 'done_unread':
            bg_grad.setColorAt(0.0, QColor('#162820' if not self.hovered else '#1C3328'))
            bg_grad.setColorAt(1.0, QColor('#131917'))
            bd = QColor(52, 211, 153, 86)
            accent = QColor('#34D399')
            badge_txt = 'Completed'
        else:
            bg_grad.setColorAt(0.0, QColor('#1B1B1F' if not self.hovered else '#23242A'))
            bg_grad.setColorAt(1.0, QColor('#141418'))
            bd = QColor(255, 255, 255, 18 if not self.hovered else 42)
            accent = QColor('#8F98A6')
            badge_txt = 'Recent'

        p.fillPath(path, QBrush(bg_grad))
        p.setPen(QPen(bd, 1.0))
        p.drawPath(path)

        phase = self.t + self.phase_offset
        float_y = math.sin(phase * 2.2) * 1.8 if self.status == 'working' else 0.0
        av_cx, av_cy, av_r = 40.0, h / 2.0 + float_y, 25.0
        ring_rect = QRectF(av_cx - av_r - 3.2, av_cy - av_r - 3.2, (av_r + 3.2) * 2, (av_r + 3.2) * 2)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 48), 2.0))
        p.drawEllipse(ring_rect)

        if self.status == 'working':
            start_deg = int(((-phase * 115.0) % 360.0) * 16)
            p.setPen(QPen(accent, 2.6, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ring_rect, start_deg, 110 * 16)
        elif self.status == 'needs_you' or self.stuck:
            p.setPen(QPen(accent, 2.2))
            p.drawEllipse(ring_rect)

        p.drawPixmap(int(av_cx - av_r), int(av_cy - av_r), self.pm)

        tx, tw = 78.0, w - 90.0

        f_name = QFont('Segoe UI'); f_name.setPixelSize(15); f_name.setWeight(QFont.DemiBold)
        p.setFont(f_name); p.setPen(QColor('#F3F5F8'))
        name_w = p.fontMetrics().horizontalAdvance(self.bot)
        p.drawText(QRectF(tx, 10, min(name_w + 4, tw - 175), 22), Qt.AlignLeft | Qt.AlignVCenter, self.bot)

        cx = tx + min(name_w + 8, tw - 170)
        f_sm = QFont('Segoe UI'); f_sm.setPixelSize(12); p.setFont(f_sm)
        dw = p.fontMetrics().horizontalAdvance(self.dept) + 12
        p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 16))
        p.drawRoundedRect(QRectF(cx, 12, dw, 19), 5, 5)
        p.setPen(QColor('#AAB2BF'))
        p.drawText(QRectF(cx, 12, dw, 19), Qt.AlignCenter, self.dept)
        cx += dw + 5

        f_bg = QFont('Segoe UI'); f_bg.setPixelSize(12); f_bg.setWeight(QFont.DemiBold)
        p.setFont(f_bg)
        bw = p.fontMetrics().horizontalAdvance(badge_txt) + 22
        p.setPen(Qt.NoPen); p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 36))
        p.drawRoundedRect(QRectF(cx, 12, bw, 19), 5, 5)

        dot_alpha = 255
        if self.status == 'working' or self.is_overdue:
            dot_alpha = int(255 * (0.42 + 0.58 * (0.5 + 0.5 * math.sin(phase * 2.6))))
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), dot_alpha))
        p.drawEllipse(QPointF(cx + 8.5, 21.5), 3.1, 3.1)
        p.setPen(accent)
        p.drawText(QRectF(cx + 15, 12, bw - 16, 19), Qt.AlignLeft | Qt.AlignVCenter, badge_txt)

        f_tm = QFont('Segoe UI'); f_tm.setPixelSize(12); p.setFont(f_tm); p.setPen(QColor('#7C8494'))
        p.drawText(QRectF(tx, 10, tw, 22), Qt.AlignRight | Qt.AlignVCenter, self.rel_time)

        f_sum = QFont('Segoe UI'); f_sum.setPixelSize(13); p.setFont(f_sum); p.setPen(QColor('#CFD5DF'))
        sum_h = h - 46 - (18 if self.collab_tag else 4)
        p.drawText(QRectF(tx, 38, tw, sum_h), Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, self.summary)

        if self.collab_tag:
            f_cb = QFont('Segoe UI'); f_cb.setPixelSize(12); p.setFont(f_cb); p.setPen(QColor('#6EC2FF'))
            p.drawText(QRectF(tx, h - 22, tw, 17), Qt.AlignLeft | Qt.AlignVCenter, self.collab_tag)

        if self.status == 'working':
            p.setClipPath(path)
            bar_y = h - 2.4
            p.fillRect(QRectF(0, bar_y, w, 2.4), QColor(58, 162, 255, 26))
            pos = ((phase * 0.32) % 1.4) - 0.2
            seg_w = w * 0.36
            x0 = pos * w
            grad = QLinearGradient(x0, 0, x0 + seg_w, 0)
            grad.setColorAt(0.0, QColor(58, 162, 255, 0))
            grad.setColorAt(0.5, QColor(88, 184, 255, 230))
            grad.setColorAt(1.0, QColor(58, 162, 255, 0))
            p.fillRect(QRectF(x0, bar_y, seg_w, 2.4), QBrush(grad))
        p.end()


# ==================== ANIMATED COLLABORATION CHIP ====================
class CollabChip(QWidget):
    def __init__(self, src_bot, dst_bot, is_live, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.src_bot, self.dst_bot, self.is_live, self.on_click_bot = src_bot, dst_bot, is_live, on_click_bot
        self.hovered = False
        self.t = 0.0
        self.setFixedHeight(30)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_time(self, t):
        if self.is_live:
            self.t = t
            self.update()

    def enterEvent(self, e): self.hovered = True; self.update()
    def leaveEvent(self, e): self.hovered = False; self.update()
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.on_click_bot:
            self.on_click_bot(self.src_bot if e.position().x() < self.width() / 2 else self.dst_bot)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 7, 7)

        if self.is_live:
            bg, bd, arr_c, txt_c = QColor(58, 162, 255, 22 if not self.hovered else 36), QColor(58, 162, 255, 84), QColor('#3AA2FF'), QColor('#E8EEF6')
        else:
            bg, bd, arr_c, txt_c = QColor('#18191E' if not self.hovered else '#21232A'), QColor(255, 255, 255, 18), QColor('#7C8698'), QColor('#9BA4B2')

        p.fillPath(path, bg); p.setPen(QPen(bd, 1.0)); p.drawPath(path)
        f = QFont('Segoe UI'); f.setPixelSize(12); f.setWeight(QFont.DemiBold if self.is_live else QFont.Normal)
        p.setFont(f); p.setPen(txt_c)

        half = w / 2.0
        p.drawText(QRectF(8, 0, half - 22, h), Qt.AlignRight | Qt.AlignVCenter, self.src_bot)
        p.drawText(QRectF(half + 22, 0, half - 30, h), Qt.AlignLeft | Qt.AlignVCenter, self.dst_bot)

        ax1, ax2, ay = half - 16, half + 16, h / 2.0
        p.setPen(QPen(QColor(arr_c.red(), arr_c.green(), arr_c.blue(), 130), 1.5))
        p.drawLine(QPointF(ax1, ay), QPointF(ax2 - 4, ay))
        tri = QPainterPath()
        tri.moveTo(ax2, ay); tri.lineTo(ax2 - 6, ay - 3.5); tri.lineTo(ax2 - 6, ay + 3.5); tri.closeSubpath()
        p.fillPath(tri, arr_c)
        if self.is_live:
            dx = ax1 + ((self.t * 0.75) % 1.0) * (ax2 - ax1 - 4)
            p.setPen(Qt.NoPen); p.setBrush(QColor('#93D2FF'))
            p.drawEllipse(QPointF(dx, ay), 2.5, 2.5)
        p.end()


# ==================== ORG-TREE BRACKET & ENLARGED DESK TILE ====================
class OrgTreeBracket(QWidget):
    def __init__(self, active_blue=False, parent=None):
        super().__init__(parent)
        self.setFixedHeight(12)
        self.active_blue = active_blue

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        col = QColor(58, 162, 255, 82) if self.active_blue else QColor(243, 208, 120, 44)
        p.setPen(QPen(col, 1.2))
        mid_y = h / 2.0
        p.drawLine(QPointF(w * 0.5, 0), QPointF(w * 0.5, mid_y))
        p.drawLine(QPointF(w * 0.16, mid_y), QPointF(w * 0.84, mid_y))
        for frac in (0.16, 0.50, 0.84):
            p.drawLine(QPointF(w * frac, mid_y), QPointF(w * frac, h))
        p.end()


class EnlargedDeskTile(QWidget):
    def __init__(self, emp, avatars_dir, overdue_mins_threshold=3.0, is_leader=False, role_badge='', phase_offset=0.0, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.on_click_bot = on_click_bot
        self.phase_offset = phase_offset
        self.is_leader = is_leader
        self.role_badge = role_badge
        self.hovered = False
        self.t = 0.0
        self.setFixedHeight(62 if is_leader else 56)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(QCursor(Qt.PointingHandCursor))

        self.bot = emp.get('bot', 'Agent')
        self.status = emp.get('status', 'idle')
        self.stuck = bool(emp.get('stuck'))
        self.overdue_mins = get_needs_overdue_mins(emp)
        self.is_overdue = (self.status == 'needs_you' and self.overdue_mins >= overdue_mins_threshold)
        self.rel_time = emp.get('rel_time', '')
        self.is_active = self.status in ('needs_you', 'working', 'done_unread') or self.stuck
        self.av_size = 38 if is_leader else 34
        self.pm = get_circle_pixmap(self.bot, emp.get('avatar_path'), avatars_dir, self.av_size, dimmed=(not self.is_active and not is_leader))

    def set_time(self, t):
        if self.status == 'working' or self.is_overdue or self.stuck:
            self.t = t
            self.update()

    def enterEvent(self, e): self.hovered = True; self.update()
    def leaveEvent(self, e): self.hovered = False; self.update()
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.on_click_bot:
            self.on_click_bot(self.bot)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 8, 8)

        if self.stuck or self.is_overdue:
            dot_c, bg, bd, txt_c = QColor('#EF4444'), QBrush(QColor(239, 68, 68, 34)), QColor(239, 68, 68, 155), QColor('#FFF5F5')
            st_txt = f'Urgent {int(self.overdue_mins)}m' if self.is_overdue else 'Stuck'
        elif self.status == 'needs_you':
            dot_c, bg, bd, txt_c = QColor('#F59E0B'), QBrush(QColor(245, 158, 11, 28)), QColor(245, 158, 11, 130), QColor('#FFFBF2')
            st_txt = f'Needs You · {self.rel_time}'
        elif self.status == 'working':
            dot_c = QColor('#3AA2FF')
            g = QLinearGradient(0, 0, w, 0)
            g.setColorAt(0.0, QColor('#172A40' if not self.hovered else '#1E3652'))
            g.setColorAt(1.0, QColor('#151A22'))
            bg, bd, txt_c = QBrush(g), QColor(58, 162, 255, 110), QColor('#F3F8FF')
            st_txt = f'Working · {self.rel_time}'
        elif self.status == 'done_unread':
            dot_c, bg, bd, txt_c = QColor('#34D399'), QBrush(QColor('#162820')), QColor(52, 211, 153, 88), QColor('#ECFDF5')
            st_txt = f'Done · {self.rel_time}'
        else:
            if self.is_leader:
                bg, bd, txt_c = QBrush(QColor('#1D1B18' if not self.hovered else '#272420')), QColor(243, 208, 120, 44), QColor('#E8E2D5')
            else:
                bg, bd, txt_c = QBrush(QColor('#16171C' if not self.hovered else '#20222A')), QColor(255, 255, 255, 14), QColor('#9AA2B0')
            dot_c = QColor(255, 255, 255, 48)
            st_txt = f'Resting · {self.rel_time}'

        p.fillPath(path, bg); p.setPen(QPen(bd, 1.0)); p.drawPath(path)

        av_y = (h - self.av_size) // 2
        if self.status == 'working':
            av_y += int(round(math.sin((self.t + self.phase_offset) * 2.2) * 1.4))
            p.setPen(QPen(dot_c, 2.0)); p.drawEllipse(QRectF(8.5, av_y - 1.5, self.av_size + 3, self.av_size + 3))
        elif self.is_overdue or self.status == 'needs_you':
            p.setPen(QPen(dot_c, 1.8)); p.drawEllipse(QRectF(8.5, av_y - 1.5, self.av_size + 3, self.av_size + 3))
        p.drawPixmap(10, av_y, self.pm)

        tx, tw = 10 + self.av_size + 9, w - (10 + self.av_size + 22)
        f_n = QFont('Segoe UI'); f_n.setPixelSize(14 if self.is_leader else 13); f_n.setWeight(QFont.DemiBold if (self.is_active or self.is_leader) else QFont.Medium)
        p.setFont(f_n); p.setPen(txt_c)

        badge_space = 0
        if self.role_badge:
            badge_space = p.fontMetrics().horizontalAdvance(self.role_badge) + 16
        elided_name = p.fontMetrics().elidedText(self.bot, Qt.ElideRight, max(24, int(tw - badge_space - 6)))
        name_w = p.fontMetrics().horizontalAdvance(elided_name)
        p.drawText(QRectF(tx, 7 if self.is_leader else 6, tw - badge_space, 21), Qt.AlignLeft | Qt.AlignVCenter, elided_name)

        if self.role_badge:
            rx = tx + name_w + 6
            f_rb = QFont('Segoe UI'); f_rb.setPixelSize(11); f_rb.setWeight(QFont.DemiBold); p.setFont(f_rb)
            rbw = p.fontMetrics().horizontalAdvance(self.role_badge) + 10
            p.setPen(Qt.NoPen); p.setBrush(QColor(243, 208, 120, 34))
            p.drawRoundedRect(QRectF(rx, 9, rbw, 17), 4, 4)
            p.setPen(QColor('#E8C97E'))
            p.drawText(QRectF(rx, 9, rbw, 17), Qt.AlignCenter, self.role_badge)

        f_s = QFont('Segoe UI'); f_s.setPixelSize(12); p.setFont(f_s)
        p.setPen(dot_c if self.is_active else QColor('#737B89'))
        p.drawText(QRectF(tx, 32 if self.is_leader else 29, tw, 18), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(st_txt, Qt.ElideRight, max(20, int(tw))))

        alpha = dot_c.alpha()
        if self.status == 'working' or self.is_overdue:
            alpha = int(255 * (0.42 + 0.58 * (0.5 + 0.5 * math.sin((self.t + self.phase_offset) * 2.5))))
        p.setPen(Qt.NoPen); p.setBrush(QColor(dot_c.red(), dot_c.green(), dot_c.blue(), alpha))
        p.drawEllipse(QPointF(w - 11, h / 2.0), 3.2 if self.is_active else 2.4, 3.2 if self.is_active else 2.4)
        p.end()


class BridgeSignals(QObject):
    orca_ready = Signal(dict)
    hw_ready = Signal(dict)
    weather_ready = Signal(str)
    toast_msg = Signal(str)


# ==================== ADAPTIVE PORTRAIT + LANDSCAPE STUDIO ====================
class OrcaVerticalStudio(QWidget):
    def __init__(self, cfg, orient_override=None, pos_override=None, mon_override=None, demo_override=None, preview_size=None, floating=False):
        super().__init__()
        self.cfg = cfg
        self.floating = floating
        self.demo_mode = demo_override if demo_override is not None else (cfg.get('mode', 'demo') == 'demo')
        self.orca_cfg = cfg.get('orca') or {}
        self.hw_cfg = cfg.get('hardware') or {}
        self.wx_cfg = cfg.get('weather') or {}
        self.depts = cfg.get('departments') or []
        self.overdue_threshold = float(self.orca_cfg.get('overdue_alert_minutes', 3))
        self.avatars_dir = self.orca_cfg.get('avatars_dir') or ''
        self.orca_cli = self.orca_cfg.get('orca_cli') or 'orca'

        self.setWindowTitle('OrcaVerticalStudio')
        self.setWindowFlags(Qt.FramelessWindowHint if floating else (Qt.FramelessWindowHint | Qt.Tool))
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        if preview_size:
            self.win_w, self.win_h = preview_size
            self.orientation = 'portrait' if self.win_h > self.win_w else 'landscape'
            self.setFixedSize(self.win_w, self.win_h)
        else:
            disp_cfg = cfg.get('display') or {}
            mon = select_monitor(mon_override or disp_cfg.get('monitor', 'auto'), orient_override or disp_cfg.get('orientation', 'auto'))
            x, y, w, h, self.orientation = compute_geometry(mon, disp_cfg, orient_override, pos_override)
            self.win_w, self.win_h = w, h
            self.setFixedSize(w, h)
            self.move(x, y)

        self.signals = BridgeSignals()
        self.signals.orca_ready.connect(self._apply_orca)
        self.signals.hw_ready.connect(self._apply_hw)
        self.signals.weather_ready.connect(lambda txt: self.lbl_weather.setText(txt))
        self.signals.toast_msg.connect(self._show_toast)

        self.dept_filter = 'ALL'
        self.orca_data = {}
        self.last_orca_sig = None
        self.animated_widgets = []
        self.anim_t = 0.0
        self.running = True
        self.is_preview = bool(preview_size)

        self._build_ui()
        if not self.is_preview:
            self._start_loops()

    def showEvent(self, event):
        super().showEvent(event)
        if not self.is_preview and not self.floating:
            apply_desktop_widget_style(int(self.winId()))

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and self.floating:
            self.close()
        super().keyPressEvent(event)

    def _dept_for_bot(self, bot_name):
        for d in self.depts:
            if bot_name in (d.get('members') or []):
                return d['name']
            for pref in (d.get('match_prefixes') or []):
                if bot_name.startswith(pref):
                    return d['name']
        return self.depts[0]['name'] if self.depts else 'General'

    def _short_for_dept(self, dept_name):
        for d in self.depts:
            if d['name'] == dept_name:
                return d.get('short') or dept_name
        return dept_name

    def _on_click_bot(self, bot_name):
        focus_bot_in_orca(bot_name, self.orca_cli, self.demo_mode, on_status=lambda m: self.signals.toast_msg.emit(m))

    def _build_ui(self):
        self.setStyleSheet("""
            QWidget {
                font-family: "Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI";
                color: #EFF2F7;
            }
            QFrame#SegWrap {
                background: #121318;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 8px;
            }
            QPushButton#ActionBtn {
                background: rgba(34, 36, 44, 0.88);
                border: 1px solid rgba(255, 255, 255, 0.10);
                border-radius: 7px;
                color: #D8DEE9;
                font-size: 12px;
                font-weight: 600;
                padding: 0 11px;
                min-height: 28px;
                max-height: 28px;
            }
            QPushButton#ActionBtn:hover {
                background: rgba(58, 162, 255, 0.14);
                border-color: rgba(58, 162, 255, 0.58);
                color: #7CC7FF;
            }
            QPushButton#PrimaryBtn {
                background: rgba(58, 162, 255, 0.16);
                border: 1px solid rgba(58, 162, 255, 0.72);
                border-radius: 7px;
                color: #7CC7FF;
                font-size: 12px;
                font-weight: 600;
                padding: 0 13px;
                min-height: 28px;
                max-height: 28px;
            }
            QPushButton#PrimaryBtn:hover {
                background: rgba(58, 162, 255, 0.28);
                color: #FFFFFF;
            }
            QPushButton#SegBtn {
                background: transparent;
                border: none;
                border-radius: 6px;
                color: #8F98A8;
                font-size: 12px;
                font-weight: 500;
                padding: 0 10px;
                min-height: 26px;
                max-height: 26px;
            }
            QPushButton#SegBtn:hover { color: #F0F4F8; }
            QPushButton#SegBtnActive {
                background: rgba(58, 162, 255, 0.16);
                border: 1px solid rgba(58, 162, 255, 0.56);
                border-radius: 6px;
                color: #7CC7FF;
                font-size: 12px;
                font-weight: 600;
                padding: 0 10px;
                min-height: 26px;
                max-height: 26px;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)

        # ==================== BAND 1: COMPACT SEMANTIC HARDWARE RING BAR (90px) ====================
        b1 = ObsidianGlassCard(radius=12)
        b1.setFixedHeight(90)
        b1_lay = QHBoxLayout(b1)
        b1_lay.setContentsMargins(18, 10, 18, 10)
        b1_lay.setSpacing(12)

        clk_col = QVBoxLayout(); clk_col.setSpacing(1)
        self.lbl_clock = QLabel('14:30')
        self.lbl_clock.setStyleSheet('font-family: "Cascadia Mono", Consolas; font-size: 24px; font-weight: 600; color: #F2F5FA;')
        self.lbl_date = QLabel('Mon · Dec 28')
        self.lbl_date.setStyleSheet('font-size: 12px; color: #96A0B0;')
        self.lbl_weather = QLabel(self.wx_cfg.get('city', 'Local'))
        self.lbl_weather.setStyleSheet('font-size: 12px; color: #B4BECE;')
        clk_col.addWidget(self.lbl_clock); clk_col.addWidget(self.lbl_date); clk_col.addWidget(self.lbl_weather)
        clk_wrap = QWidget(); clk_wrap.setFixedWidth(182); clk_wrap.setLayout(clk_col)
        b1_lay.addWidget(clk_wrap)

        vsep = QFrame(); vsep.setFixedWidth(1)
        vsep.setStyleSheet('background: rgba(255, 255, 255, 0.08); margin: 6px 0;')
        b1_lay.addWidget(vsep)

        self.ring_ram  = SemanticRingGauge('RAM Free')
        self.ring_cpu  = SemanticRingGauge('CPU Load')
        self.ring_gpu  = SemanticRingGauge('GPU VRAM')
        self.ring_disk = SemanticRingGauge('Disk Free')
        for rg in (self.ring_ram, self.ring_cpu, self.ring_gpu, self.ring_disk):
            b1_lay.addWidget(rg, 1)

        root.addWidget(b1)

        # ==================== BAND 2: ADAPTIVE AI EMPLOYEE STUDIO ====================
        b2 = ObsidianGlassCard(radius=12)
        b2_lay = QVBoxLayout(b2)
        b2_lay.setContentsMargins(18, 14, 18, 14)
        b2_lay.setSpacing(10)

        h2 = QHBoxLayout(); h2.setSpacing(10)
        t2 = QLabel('Orca AI Employee Studio')
        t2.setStyleSheet('font-size: 20px; font-weight: 600; color: #F2F5FA;')
        h2.addWidget(t2)

        self.lbl_counts = QLabel('Syncing...')
        self.lbl_counts.setStyleSheet('font-size: 13px; color: #96A0B0; margin-left: 4px;')
        h2.addWidget(self.lbl_counts)

        self.lbl_toast = QLabel('')
        self.lbl_toast.setStyleSheet('font-size: 12px; font-weight: 600; color: #7CC7FF; margin-left: 6px;')
        h2.addWidget(self.lbl_toast)
        h2.addStretch()

        seg_wrap = QFrame(); seg_wrap.setObjectName('SegWrap')
        seg_lay = QHBoxLayout(seg_wrap)
        seg_lay.setContentsMargins(3, 3, 3, 3); seg_lay.setSpacing(2)
        self.dept_btns = {}
        tabs = [('ALL', 'All')] + [(d['name'], d.get('short', d['name'])) for d in self.depts[:4]]
        for dkey, dlabel in tabs:
            sb = QPushButton(dlabel)
            sb.setObjectName('SegBtnActive' if dkey == 'ALL' else 'SegBtn')
            sb.setCursor(QCursor(Qt.PointingHandCursor))
            sb.clicked.connect(lambda checked=False, dk=dkey: self._set_dept_filter(dk))
            seg_lay.addWidget(sb)
            self.dept_btns[dkey] = sb
        h2.addWidget(seg_wrap)

        btn_orca = QPushButton('Open Orca')
        btn_orca.setObjectName('PrimaryBtn')
        btn_orca.setCursor(QCursor(Qt.PointingHandCursor))
        btn_orca.clicked.connect(lambda: bring_orca_to_front())
        h2.addWidget(btn_orca)

        if self.floating:
            btn_cls = QPushButton('×')
            btn_cls.setObjectName('ActionBtn')
            btn_cls.setFixedWidth(30)
            btn_cls.setToolTip('Close preview (Esc)')
            btn_cls.setCursor(QCursor(Qt.PointingHandCursor))
            btn_cls.clicked.connect(self.close)
            h2.addWidget(btn_cls)
        b2_lay.addLayout(h2)

        self.studio_body = QWidget()
        self.studio_body.setStyleSheet('background: transparent;')
        if self.orientation == 'landscape':
            self.body_lay = QHBoxLayout(self.studio_body)
            self.body_lay.setContentsMargins(0, 0, 0, 0)
            self.body_lay.setSpacing(14)
        else:
            self.body_lay = QVBoxLayout(self.studio_body)
            self.body_lay.setContentsMargins(0, 0, 0, 0)
            self.body_lay.setSpacing(10)
        b2_lay.addWidget(self.studio_body, 1)

        root.addWidget(b2, 1)

    def _show_toast(self, msg):
        self.lbl_toast.setText(msg)
        QTimer.singleShot(3500, lambda: self.lbl_toast.setText(''))

    def _set_dept_filter(self, dk):
        self.dept_filter = dk
        for k, b in self.dept_btns.items():
            b.setObjectName('SegBtnActive' if k == dk else 'SegBtn')
            b.style().unpolish(b); b.style().polish(b)
        self.last_orca_sig = None
        if self.orca_data:
            self._apply_orca(self.orca_data)

    def _start_loops(self):
        self.anim_timer = QTimer(self)
        self.anim_timer.timeout.connect(self._on_anim_tick)
        self.anim_timer.start(42)

        self.clk_timer = QTimer(self)
        self.clk_timer.timeout.connect(self._update_clock)
        self.clk_timer.start(1000)
        self._update_clock()

        threading.Thread(target=self._hw_loop, daemon=True).start()
        threading.Thread(target=self._orca_loop, daemon=True).start()
        if self.wx_cfg.get('enabled'):
            threading.Thread(target=self._weather_loop, daemon=True).start()

    def _on_anim_tick(self):
        self.anim_t += 0.042
        for rg in (self.ring_ram, self.ring_cpu, self.ring_gpu, self.ring_disk):
            rg.tick_ease()
        for w in self.animated_widgets:
            w.set_time(self.anim_t)

    def _update_clock(self):
        self.lbl_clock.setText(time.strftime('%H:%M'))
        self.lbl_date.setText(time.strftime('%a · %b %d'))
        if self.floating:
            return
        try:
            hwnd = int(self.winId())
            user32 = ctypes.windll.user32
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 4)
            owner = find_desktop_owner_hwnd()
            get_lp = getattr(user32, 'GetWindowLongPtrW', user32.GetWindowLongW)
            get_lp.argtypes = [ctypes.c_void_p, ctypes.c_int]
            get_lp.restype = ctypes.c_void_p
            if owner and get_lp(ctypes.c_void_p(hwnd), -8) != owner:
                apply_desktop_widget_style(hwnd)
        except Exception:
            pass

    def _weather_loop(self):
        lat = self.wx_cfg.get('latitude')
        lon = self.wx_cfg.get('longitude')
        city = self.wx_cfg.get('city', 'Local')
        if lat is None or lon is None:
            return
        while self.running:
            try:
                url = f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m&timezone=auto'
                with urllib.request.urlopen(url, timeout=5) as r:
                    cur = (json.loads(r.read().decode('utf-8')).get('current') or {})
                    t = cur.get('temperature_2m')
                    if isinstance(t, (int, float)):
                        self.signals.weather_ready.emit(f'{city} {t:.1f}°C')
            except Exception:
                pass
            time.sleep(1800)

    def _collect_hw_once(self):
        cpu = psutil.cpu_percent(interval=0.25)
        vm = psutil.virtual_memory()
        d1 = self.hw_cfg.get('primary_disk') or 'C:'
        d2 = self.hw_cfg.get('secondary_disk') or ''
        disk_main = d2 if (d2 and os.path.exists(d2 + '\\')) else d1
        dm = psutil.disk_usage(disk_main + '\\')
        dc = psutil.disk_usage(d1 + '\\')

        gpu_ok, gpu_temp, gpu_util, vram_free, vram_ratio = False, 0, 0, 0.0, 0.0
        if self.hw_cfg.get('show_gpu', True):
            try:
                out = subprocess.check_output(
                    ['nvidia-smi', '--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'],
                    timeout=2, creationflags=0x08000000
                ).decode('utf-8', errors='ignore').strip()
                if out:
                    parts = [x.strip() for x in out.splitlines()[0].split(',')]
                    gpu_temp, gpu_util = int(float(parts[0])), int(float(parts[1]))
                    u_gb, t_gb = float(parts[2]) / 1024.0, max(0.1, float(parts[3]) / 1024.0)
                    vram_free, vram_ratio, gpu_ok = max(0.0, t_gb - u_gb), max(0.0, (t_gb - u_gb) / t_gb), True
            except Exception:
                pass

        return {
            'cpu': cpu,
            'ram_free_gb': vm.available / (1024 ** 3), 'ram_tot_gb': vm.total / (1024 ** 3),
            'ram_free_ratio': vm.available / vm.total if vm.total else 0.0,
            'disk_label': disk_main, 'disk_free_gb': dm.free / (1024 ** 3),
            'disk_free_ratio': dm.free / dm.total if dm.total else 0.0,
            'c_free_gb': dc.free / (1024 ** 3), 'd1': d1,
            'gpu_ok': gpu_ok, 'gpu_temp': gpu_temp, 'gpu_util': gpu_util,
            'vram_free_gb': vram_free, 'vram_free_ratio': vram_ratio,
        }

    def _hw_loop(self):
        psutil.cpu_percent(interval=None)
        while self.running:
            try:
                self.signals.hw_ready.emit(self._collect_hw_once())
            except Exception:
                pass
            time.sleep(2.4)

    def _apply_hw(self, d, instant=False):
        self.ring_ram.set_data(d['ram_free_ratio'], f"{d['ram_free_gb']:.1f}G", f"of {d['ram_tot_gb']:.0f}G", mode='free', instant=instant)
        self.ring_cpu.set_data(d['cpu'] / 100.0, f"{d['cpu']:.0f}%", 'Utilization', mode='load', instant=instant)
        if d['gpu_ok']:
            self.ring_gpu.set_data(d['vram_free_ratio'], f"{d['vram_free_gb']:.1f}G", f"{d['gpu_temp']}°C · {d['gpu_util']}%", mode='free', instant=instant)
        else:
            self.ring_gpu.set_data(1.0 - d['cpu'] / 100.0, 'N/A', 'No NVIDIA GPU', mode='free', instant=instant)
        sub_d = f"{d['d1']} {d['c_free_gb']:.0f}G free" if d['disk_label'] != d['d1'] else 'System Drive'
        self.ring_disk.title = f"{d['disk_label']} Free"
        self.ring_disk.set_data(d['disk_free_ratio'], f"{d['disk_free_gb']:.0f}G", sub_d, mode='free', instant=instant)

    def _orca_loop(self):
        api_url = self.orca_cfg.get('status_api')
        while self.running:
            try:
                if self.demo_mode:
                    self.signals.orca_ready.emit(build_demo_payload())
                elif api_url:
                    req = urllib.request.Request(api_url, headers={'Cache-Control': 'no-cache'})
                    with urllib.request.urlopen(req, timeout=4) as r:
                        self.signals.orca_ready.emit(json.loads(r.read().decode('utf-8', errors='replace')))
            except Exception:
                if not self.orca_data:
                    self.signals.orca_ready.emit(build_demo_payload())
            time.sleep(5)

    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _make_section_label(self, title, sub_text=''):
        row = QHBoxLayout(); row.setSpacing(10)
        bar = QFrame(); bar.setFixedSize(3, 14)
        bar.setStyleSheet('background: #3AA2FF; border: none; border-radius: 1px;')
        t = QLabel(title); t.setStyleSheet('font-size: 14px; font-weight: 600; color: #F0F4F8;')
        row.addWidget(bar); row.addWidget(t)
        if sub_text:
            s = QLabel(sub_text); s.setStyleSheet('font-size: 12px; color: #838C9C;')
            row.addWidget(s)
        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet('background: rgba(255, 255, 255, 0.08); border: none;')
        row.addWidget(line, 1)
        return row

    def _make_org_studio_room(self, dept_cfg, members, cols, room_h, phase_start):
        dept_name = dept_cfg['name']
        room = QFrame(); room.setObjectName('DeptRoom'); room.setFixedHeight(room_h)
        room.setStyleSheet("""
            QFrame#DeptRoom {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #18181D, stop:1 #111216);
                border: 1px solid rgba(243, 208, 120, 0.12);
                border-radius: 10px;
            }
        """)
        rl = QVBoxLayout(room); rl.setContentsMargins(12, 9, 12, 9); rl.setSpacing(5)

        n_over  = sum(1 for m in members if m.get('status') == 'needs_you' and get_needs_overdue_mins(m) >= self.overdue_threshold)
        n_needs = sum(1 for m in members if m.get('status') == 'needs_you') - n_over
        n_work  = sum(1 for m in members if m.get('status') == 'working')
        n_done  = sum(1 for m in members if m.get('status') == 'done_unread')
        n_rest  = len(members) - n_over - n_needs - n_work - n_done

        hr = QHBoxLayout(); hr.setSpacing(8)
        dot_c = '#EF4444' if n_over else ('#F59E0B' if n_needs else ('#3AA2FF' if n_work else '#6E7685'))
        bar = QFrame(); bar.setFixedSize(3, 14); bar.setStyleSheet(f'background: {dot_c}; border: none; border-radius: 1px;')
        nm = QLabel(dept_name); nm.setStyleSheet('font-size: 14px; font-weight: 600; color: #F2F5FA; border: none; background: transparent;')

        sp = []
        if n_over:  sp.append(f'<span style="color:#EF4444;font-weight:600;">Urgent {n_over}</span>')
        if n_needs: sp.append(f'<span style="color:#F59E0B;font-weight:600;">Review {n_needs}</span>')
        if n_work:  sp.append(f'<span style="color:#3AA2FF;font-weight:600;">Active {n_work}</span>')
        if n_done:  sp.append(f'<span style="color:#34D399;font-weight:600;">Done {n_done}</span>')
        sp.append(f'<span style="color:#7A8394;">Rest {n_rest}</span>')
        st_lbl = QLabel(' · '.join(sp)); st_lbl.setStyleSheet('font-size: 12px; border: none; background: transparent;')
        hr.addWidget(bar); hr.addWidget(nm); hr.addStretch(); hr.addWidget(st_lbl)
        rl.addLayout(hr)

        emp_map = {m.get('bot'): m for m in members}
        leaders, leader_names = [], set()
        for ld in (dept_cfg.get('leaders') or []):
            ln = ld.get('name')
            if ln in emp_map:
                leaders.append((emp_map[ln], ld.get('role', 'Lead')))
                leader_names.add(ln)
        if not leaders and members:
            leaders.append((members[0], 'Lead'))
            leader_names.add(members[0].get('bot'))
        team = [m for m in members if m.get('bot') not in leader_names]

        l_row = QHBoxLayout(); l_row.setSpacing(8)
        for idx, (lemp, rbadge) in enumerate(leaders):
            lt = EnlargedDeskTile(lemp, self.avatars_dir, self.overdue_threshold, is_leader=True, role_badge=rbadge, phase_offset=(phase_start + idx) * 0.7, on_click_bot=self._on_click_bot)
            l_row.addWidget(lt, 1)
            if lt.status == 'working' or lt.is_overdue or lt.stuck:
                self.animated_widgets.append(lt)
        rl.addLayout(l_row)

        rl.addWidget(OrgTreeBracket(active_blue=(n_work > 0)))

        max_team = cols * 2
        grid = QGridLayout(); grid.setSpacing(6); grid.setContentsMargins(0, 0, 0, 0)
        shown = team[:max_team]
        for idx in range(max_team):
            if idx < len(shown):
                tile = EnlargedDeskTile(shown[idx], self.avatars_dir, self.overdue_threshold, is_leader=False, phase_offset=(phase_start + 5 + idx) * 0.6, on_click_bot=self._on_click_bot)
                grid.addWidget(tile, idx // cols, idx % cols)
                if tile.status == 'working' or tile.is_overdue or tile.stuck:
                    self.animated_widgets.append(tile)
            else:
                pad = QWidget(); pad.setFixedHeight(56); pad.setStyleSheet('background: transparent; border: none;')
                grid.addWidget(pad, idx // cols, idx % cols)
        rl.addLayout(grid)

        short = dept_cfg.get('short', dept_name)
        shown_tot = len(leaders) + len(shown)
        foot_txt = f'{len(members)} agents · click [{short}] for full roster' if len(members) > shown_tot else f'All {len(members)} agents visible · click any desk'
        foot = QLabel(foot_txt); foot.setStyleSheet('font-size: 12px; color: #727B8B; border: none; background: transparent;')
        rl.addWidget(foot)
        return room

    def _apply_orca(self, od):
        self.orca_data = od
        if od.get('weather_temp') is not None:
            self.lbl_weather.setText(f"{od.get('weather_city', '')} {od['weather_temp']:.1f}°C {od.get('weather_name', '')}".strip())

        emps = list(od.get('employees') or [])
        n_over  = sum(1 for e in emps if e.get('status') == 'needs_you' and get_needs_overdue_mins(e) >= self.overdue_threshold)
        n_needs = sum(1 for e in emps if e.get('status') == 'needs_you') - n_over
        n_work  = sum(1 for e in emps if e.get('status') == 'working')
        n_done  = sum(1 for e in emps if e.get('status') == 'done_unread')
        n_rest  = len(emps) - n_over - n_needs - n_work - n_done

        parts = []
        if n_over:  parts.append(f'<span style="color:#EF4444;font-weight:600;">Urgent {n_over}</span>')
        if n_needs: parts.append(f'<span style="color:#F59E0B;font-weight:600;">Review {n_needs}</span>')
        parts.append(f'<span style="color:#3AA2FF;font-weight:600;">Working {n_work}</span>')
        if n_done:  parts.append(f'<span style="color:#34D399;font-weight:600;">Done {n_done}</span>')
        parts.append(f'<span style="color:#838C9C;">Rest {n_rest}</span>')
        self.lbl_counts.setText(' · '.join(parts))

        sig = (self.dept_filter, tuple((e.get('bot'), e.get('status'), get_needs_overdue_mins(e) >= self.overdue_threshold, e.get('rel_time'), (e.get('summary') or '')[:60]) for e in emps))
        if sig == self.last_orca_sig:
            return
        self.last_orca_sig = sig

        self.animated_widgets = []
        self._clear_layout(self.body_lay)

        def sort_key(x):
            st = x.get('status', 'idle')
            if st == 'needs_you': p_rank = 0 if get_needs_overdue_mins(x) >= self.overdue_threshold else 1
            elif st == 'working': p_rank = 2
            elif st == 'done_unread': p_rank = 3
            else: p_rank = 4
            return (p_rank, -(x.get('last_ts') or 0))

        by_dept = {d['name']: [] for d in self.depts}
        for e in emps:
            dn = self._dept_for_bot(e.get('bot', ''))
            by_dept.setdefault(dn, []).append(e)
        for dn in by_dept:
            by_dept[dn].sort(key=sort_key)

        collab_links, partner_map = extract_live_collaborations(emps)

        # Build the two panels: Progress Stage (Left in Landscape / Top in Portrait) + Org Studios (Right in Landscape / Bottom in Portrait)
        all_active = sorted([e for e in emps if e.get('status') in ('needs_you', 'working', 'done_unread') or e.get('stuck')], key=sort_key)
        if self.dept_filter != 'ALL':
            scoped = by_dept.get(self.dept_filter) or []
            all_active = [e for e in scoped if e.get('status') in ('needs_you', 'working', 'done_unread') or e.get('stuck')]

        max_cards = 8
        display_cards = all_active[:max_cards]
        if len(display_cards) < max_cards:
            pool = (by_dept.get(self.dept_filter) if self.dept_filter != 'ALL' else emps) or []
            seen_b = {c.get('bot') for c in display_cards}
            display_cards.extend([e for e in sorted(pool, key=lambda x: -(x.get('last_ts') or 0)) if e.get('bot') not in seen_b][:max_cards - len(display_cards)])

        if self.orientation == 'landscape':
            # ==================== WIDESCREEN LANDSCAPE 2-COLUMN LAYOUT ====================
            left_col = QVBoxLayout(); left_col.setSpacing(10)
            left_col.addLayout(self._make_section_label('Active Progress Stream', 'Blue=Working · Amber=Review · Red=>3m Urgent'))

            ag = QGridLayout(); ag.setSpacing(8); ag.setContentsMargins(0, 0, 0, 0)
            card_h = max(112, min(140, (self.win_h - 280) // 4))
            for idx, m in enumerate(display_cards[:8]):
                card = ActiveProgressCard(
                    m, self._short_for_dept(self._dept_for_bot(m.get('bot', ''))),
                    self.avatars_dir, self.overdue_threshold, card_h=card_h,
                    collab_tag=partner_map.get(m.get('bot', ''), ''), phase_offset=idx * 0.8,
                    on_click_bot=self._on_click_bot
                )
                ag.addWidget(card, idx // 2, idx % 2)
                self.animated_widgets.append(card)
            left_col.addLayout(ag)

            c_row = QHBoxLayout(); c_row.setSpacing(8)
            c_lbl = QLabel('Live Collab')
            c_lbl.setStyleSheet('font-size: 12px; font-weight: 600; color: #7CC7FF; background: rgba(58,162,255,0.12); border: 1px solid rgba(58,162,255,0.38); border-radius: 6px; padding: 0 9px; min-height: 30px; max-height: 30px;')
            c_row.addWidget(c_lbl)
            for src, dst, tag, is_live in collab_links[:2]:
                chip = CollabChip(src, dst, is_live, on_click_bot=self._on_click_bot)
                c_row.addWidget(chip, 1)
                if is_live:
                    self.animated_widgets.append(chip)
            left_col.addLayout(c_row)
            left_col.addStretch()

            right_col = QVBoxLayout(); right_col.setSpacing(10)
            right_col.addLayout(self._make_section_label('Department Org-Tree Studios', 'Leaders + 2-Row Team Desks'))
            room_h = max(248, (self.win_h - 230) // 2)
            d_list = self.depts[:4]
            if len(d_list) >= 2:
                rt = QHBoxLayout(); rt.setSpacing(10)
                rt.addWidget(self._make_org_studio_room(d_list[0], by_dept.get(d_list[0]['name'], []), cols=2, room_h=room_h, phase_start=0), 1)
                rt.addWidget(self._make_org_studio_room(d_list[1], by_dept.get(d_list[1]['name'], []), cols=2, room_h=room_h, phase_start=15), 1)
                right_col.addLayout(rt)
            if len(d_list) >= 4:
                rb = QHBoxLayout(); rb.setSpacing(10)
                rb.addWidget(self._make_org_studio_room(d_list[2], by_dept.get(d_list[2]['name'], []), cols=2, room_h=room_h, phase_start=30), 1)
                rb.addWidget(self._make_org_studio_room(d_list[3], by_dept.get(d_list[3]['name'], []), cols=2, room_h=room_h, phase_start=45), 1)
                right_col.addLayout(rb)
            right_col.addStretch()

            self.body_lay.addLayout(left_col, 48)
            self.body_lay.addLayout(right_col, 52)
        else:
            # ==================== PORTRAIT 50 / 50 STACKED LAYOUT ====================
            avail_h = self.win_h - 190
            card_h = max(116, min(142, int(avail_h * 0.44) // 4))
            room_h = max(254, min(286, int(avail_h * 0.48) // 2))

            self.body_lay.addLayout(self._make_section_label('Active Progress Stream (8 Cards)', 'Blue=Working · Amber=Review · Red=>3m Urgent'))
            ag = QGridLayout(); ag.setSpacing(8); ag.setContentsMargins(0, 0, 0, 0)
            for idx, m in enumerate(display_cards[:8]):
                card = ActiveProgressCard(
                    m, self._short_for_dept(self._dept_for_bot(m.get('bot', ''))),
                    self.avatars_dir, self.overdue_threshold, card_h=card_h,
                    collab_tag=partner_map.get(m.get('bot', ''), ''), phase_offset=idx * 0.85,
                    on_click_bot=self._on_click_bot
                )
                ag.addWidget(card, idx // 2, idx % 2)
                self.animated_widgets.append(card)
            self.body_lay.addLayout(ag)

            c_row = QHBoxLayout(); c_row.setSpacing(8)
            c_lbl = QLabel('Live Collab')
            c_lbl.setStyleSheet('font-size: 12px; font-weight: 600; color: #7CC7FF; background: rgba(58,162,255,0.12); border: 1px solid rgba(58,162,255,0.38); border-radius: 6px; padding: 0 9px; min-height: 30px; max-height: 30px;')
            c_row.addWidget(c_lbl)
            for src, dst, tag, is_live in collab_links[:3]:
                chip = CollabChip(src, dst, is_live, on_click_bot=self._on_click_bot)
                c_row.addWidget(chip, 1)
                if is_live:
                    self.animated_widgets.append(chip)
            self.body_lay.addLayout(c_row)

            self.body_lay.addLayout(self._make_section_label('Department Org-Tree Studios', 'Leaders + 2-Row Team Desks · Click Any Desk'))
            d_list = self.depts[:4]
            if len(d_list) >= 2:
                rt = QHBoxLayout(); rt.setSpacing(10)
                rt.addWidget(self._make_org_studio_room(d_list[0], by_dept.get(d_list[0]['name'], []), cols=3, room_h=room_h, phase_start=0), 54)
                rt.addWidget(self._make_org_studio_room(d_list[1], by_dept.get(d_list[1]['name'], []), cols=2, room_h=room_h, phase_start=15), 46)
                self.body_lay.addLayout(rt)
            if len(d_list) >= 4:
                rb = QHBoxLayout(); rb.setSpacing(10)
                rb.addWidget(self._make_org_studio_room(d_list[2], by_dept.get(d_list[2]['name'], []), cols=2, room_h=room_h, phase_start=30), 54)
                rb.addWidget(self._make_org_studio_room(d_list[3], by_dept.get(d_list[3]['name'], []), cols=2, room_h=room_h, phase_start=45), 46)
                self.body_lay.addLayout(rb)

    def render_clean_preview(self, out_path):
        """Offscreen deterministic preview renderer using 100% fictional demo data (zero private info)."""
        self.lbl_clock.setText('14:30')
        self.lbl_date.setText('Mon · Dec 28')
        self._apply_hw({
            'cpu': 19.0, 'ram_free_gb': 10.4, 'ram_tot_gb': 32.0, 'ram_free_ratio': 0.325,
            'disk_label': 'D:', 'disk_free_gb': 412.0, 'disk_free_ratio': 0.44,
            'c_free_gb': 128.0, 'd1': 'C:', 'gpu_ok': True, 'gpu_temp': 41, 'gpu_util': 6,
            'vram_free_gb': 5.8, 'vram_free_ratio': 0.725,
        }, instant=True)
        self._apply_orca(build_demo_payload())
        self.anim_t = 1.25
        for w in self.animated_widgets:
            w.set_time(self.anim_t)
        self.layout().activate()
        self.adjustSize()

        # Composite studio onto black-gold atmospheric background for crisp standalone GitHub preview
        bg_pm = QPixmap(self.win_w + 44, self.win_h + 44)
        p = QPainter(bg_pm)
        g = QLinearGradient(0, 0, 0, bg_pm.height())
        g.setColorAt(0.0, QColor('#271E10'))
        g.setColorAt(0.32, QColor('#121110'))
        g.setColorAt(1.0, QColor('#0B0C0F'))
        p.fillRect(0, 0, bg_pm.width(), bg_pm.height(), QBrush(g))
        studio_pm = self.grab()
        p.drawPixmap(22, 22, studio_pm)
        p.end()

        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        bg_pm.save(out_path, 'PNG')
        print(f'Rendered clean demo preview: {out_path} ({bg_pm.width()}x{bg_pm.height()})')

    def closeEvent(self, event):
        self.running = False
        try:
            if PID_FILE.exists():
                PID_FILE.unlink()
        except Exception:
            pass
        event.accept()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Orca Vertical Studio — Adaptive Portrait & Landscape Desktop Command Center')
    parser.add_argument('--config', default=None, help='Path to config.json')
    parser.add_argument('--demo', action='store_true', help='Launch in zero-dependency Demo Mode')
    parser.add_argument('--orientation', choices=['auto', 'portrait', 'landscape'], default=None)
    parser.add_argument('--position', choices=['auto', 'bottom', 'right', 'left', 'full'], default=None)
    parser.add_argument('--monitor', default=None, help='auto | portrait | landscape | primary | <index>')
    parser.add_argument('--floating', action='store_true', help='Open as foreground interactive preview window (Esc to close)')
    parser.add_argument('--render-preview', default=None, help='Render clean offscreen demo preview PNG and exit')
    args = parser.parse_args()

    cfg = load_config(args.config)
    app = QApplication(sys.argv)

    if args.render_preview:
        sz = (1560, 880) if args.orientation == 'landscape' else (1036, 1520)
        win = OrcaVerticalStudio(cfg, orient_override=args.orientation, demo_override=True, preview_size=sz)
        win.render_clean_preview(args.render_preview)
        sys.exit(0)

    ensure_single_instance()
    win = OrcaVerticalStudio(
        cfg,
        orient_override=args.orientation,
        pos_override=args.position,
        mon_override=args.monitor,
        demo_override=True if args.demo else None,
        floating=args.floating,
    )
    win.show()
    if args.floating:
        win.raise_()
        win.activateWindow()
    sys.exit(app.exec())
