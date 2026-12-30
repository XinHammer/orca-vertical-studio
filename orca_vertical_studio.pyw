"""
Orca Vertical Studio v2.0.0 — Open-Source Windows Adaptive Multi-Agent & Hardware Desktop Studio
https://github.com/XinHammer/orca-vertical-studio · https://xinhammer.cn · MIT License (c) 2026 XinHammer

Highlights:
- Native Win32 Desktop-Pinned rendering (GWLP_HWNDPARENT + 1s self-healing guard: stays glued
  above the wallpaper even on Win+D or desktop clicks, while normal apps cover it naturally).
- 1:1 physical pixel rendering on mixed-DPI Portrait & Landscape monitors (bottom / right / left / full).
- Flagship Obsidian-Gold L0 Chief-of-Staff Cockpit + Live Collaboration Neural Flow Graph (reads local
  Orca orchestration.db strictly read-only for real-time flows only; zero stale history).
- 6-Card Live Progress Stream + Strict 2x3 Six-Equal-Cell Panorama Grid (5 customizable groups with
  clean Lead tags + Bottom-Right 6th cell "Action Inbox" sorted by Urgent > Review > Done > Today).
- Crisp vector WeatherIconWidget + 5-sample trimmed anti-spike CPU ring + optional hot-reloading
  QuickMemoWindow (2s mtime_ns/size watcher + atomic .tmp write for external AI agent pushes).
- Zero-bridge Orca auto-discovery + built-in Chinese & English zero-dependency Demo Mode!
"""
import argparse
import collections
import ctypes
import ctypes.wintypes as wt
import json
import math
import os
import re
import shutil
import sqlite3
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
    QLinearGradient, QRadialGradient
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QFrame, QSizePolicy, QLineEdit, QScrollArea
)

BASE_DIR = Path(__file__).resolve().parent
PID_FILE = BASE_DIR / '.studio.pid'


# ==================== TYPOGRAPHY HELPERS (AVOIDS WINDOWS QT WEIGHT-600 THIN FALLBACK) ====================
def ui_font(px, bold=False):
    f = QFont('Noto Sans SC Medium' if not bold else 'Noto Sans SC')
    f.setFamilies(['Noto Sans SC Medium', 'Noto Sans SC', 'Microsoft YaHei UI', 'Segoe UI'])
    f.setPixelSize(px)
    f.setWeight(QFont.Bold if bold else QFont.Medium)
    f.setHintingPreference(QFont.PreferFullHinting)
    return f


def num_font(px, bold=False):
    f = QFont('DIN Next LT Pro')
    f.setFamilies(['DIN Next LT Pro', 'Cascadia Mono', 'Segoe UI', 'Consolas'])
    f.setPixelSize(px)
    f.setWeight(QFont.Bold if bold else QFont.Medium)
    f.setHintingPreference(QFont.PreferFullHinting)
    return f


def draw_elided_multiline(p, rect, text, max_lines=2):
    """Wrap text cleanly (word-aware for Latin/ASCII, char-aware for CJK) capped at exact max_lines."""
    if not text or max_lines <= 0:
        return
    fm = p.fontMetrics()
    px = max(12, p.font().pixelSize())
    lh = min(fm.lineSpacing(), int(px * 1.32))
    max_w = int(rect.width())
    if max_w <= 10:
        return
    lines = []
    rem = text.replace('\n', ' ').strip()
    while rem and len(lines) < max_lines:
        if len(lines) == max_lines - 1:
            lines.append(fm.elidedText(rem, Qt.ElideRight, max_w))
            break
        if fm.horizontalAdvance(rem) <= max_w:
            lines.append(rem)
            break
        # Find longest prefix that fits
        cut = 0
        for i in range(1, len(rem) + 1):
            if fm.horizontalAdvance(rem[:i]) <= max_w:
                cut = i
            else:
                break
        cut = max(1, cut)
        # If breaking in the middle of an ASCII word, backtrack to last space
        if cut < len(rem) and rem[cut - 1].isascii() and rem[cut - 1].isalnum() and rem[cut].isascii() and rem[cut].isalnum():
            sp = rem.rfind(' ', 0, cut)
            if sp > 0:
                cut = sp
        lines.append(rem[:cut].rstrip())
        rem = rem[cut:].lstrip()
    y = rect.top()
    for ln in lines[:max_lines]:
        p.drawText(QRectF(rect.left(), y, rect.width(), lh), Qt.AlignLeft | Qt.AlignVCenter, ln)
        y += lh


# ==================== BILINGUAL I18N STRINGS (ZH / EN) ====================
I18N = {
    'zh': {
        'studio_title': 'AI 员工工位厅',
        'ram_free': '内存剩余', 'cpu_load': 'CPU 占用', 'gpu_vram': '显卡显存', 'disk_free': '盘余量',
        'of_total': '共 {tot}G', 'util': '平滑均值', 'no_gpu': '未检测到 N 卡', 'sys_drive': '系统盘',
        'c_free': '{d1}剩 {gb}G', 'syncing': '同步中…', 'all': '全景', 'open_orca': '打开 Orca',
        'l0_badge': '★ L0 总参谋', 'l0_open': '直达 ›', 'l0_standby': '全域待命', 'l0_working': '统筹推进中',
        'l0_done': '刚完工汇报', 'l0_default_sum': '全域总参谋待命中 · 统筹全部自定义团队与跨工位流转',
        'kpi_work': '工作中', 'kpi_review': '待拍板', 'kpi_done': '刚完工', 'kpi_active': '今日活跃',
        'flow_title': '实时协作流转图', 'flow_live': '● 实时 {n} 条流转中', 'flow_idle': '● 实时监听中 · 0 条流转',
        'flow_leg_dispatch': '派工/派活', 'flow_leg_ask': '询问/待审', 'flow_leg_done': '交差', 'flow_leg_sync': '协同',
        'flow_solo_msg': '当前均为独立作业，暂无跨员工派活或派工流转',
        'flow_quiet_msg': '当前无实时流转 · 全员静默待命中',
        'flow_standby_foot': '● 仅展示正在进行的实时派活 / 派工 / 询问，已结束自动清除（5 秒同步）',
        'flow_click_hint': '点击任意节点直达对应员工对话',
        'sec_progress': '正在推进 · 实时进展 6 联卡',
        'sec_progress_sub': '蓝=工作中 · 橙=待拍板 · 红=超{m}分催拍板 · 点击直达对话',
        'sec_progress_land': '实时进展 6 联卡',
        'sec_progress_land_sub': '蓝=工作 · 橙=待拍板 · 红=超{m}分催办',
        'sec_grid': '工位全景 · 2×3 六等分区（5 自定义分组 + 待拍板收件箱）',
        'sec_grid_sub': '主力标签精简无底色 · 右下格按「催拍板 > 待拍板 > 刚完工 > 今日交差」自动排序',
        'sec_grid_land': '2×3 六等分全景工位 & 待拍板收件箱',
        'sec_grid_land_sub': '5 分组等宽等高 + 第 6 格高优收件箱',
        'inbox_title': '待拍板 · 今日交差', 'inbox_today': '今日交差', 'inbox_empty': '今日暂无待拍板或新交差 · 全员静默',
        'lead_tag': '主力',
        'urgent': '催拍板 {m}分', 'stuck': '疑似卡住', 'needs_you': '等你拍板',
        'working': '工作中', 'completed': '刚完工', 'recent': '最近完工', 'resting': '休息中',
        'cnt_urgent': '催拍板 {n}', 'cnt_review': '待拍板 {n}', 'cnt_work': '工作中 {n}',
        'cnt_done': '刚完工 {n}', 'cnt_rest': '休息 {n}',
        'room_more': '展示 {shown}/{tot} · 点顶部「{s}」看全员',
        'room_all': '全员 {tot} 位 · 点击直达对话',
        'demo_click': '演示模式：接入 Orca 后将直接跳转「{b}」对话',
        'focusing': '正在直达「{b}」对话…', 'focused': '已切换至「{b}」对话',
        'weekdays': ['周一', '周二', '周三', '周四', '周五', '周六', '周日'],
        'standby': '当前工位待命中', 'collab_fallback': '正在处理同事发来的协作请求…',
        'memo_title': '随手清单', 'memo_clear': '清已完成', 'memo_placeholder': '记一件怕忘的事，回车添加…',
        'memo_pending': '{n} 待办', 'memo_all_clear': '全部清空',
        'memo_empty': '暂无待办 · 上方输入回车即记\n支持外部 AI 助手写入热刷新',
    },
    'en': {
        'studio_title': 'Orca Agent Studio',
        'ram_free': 'RAM Free', 'cpu_load': 'CPU Load', 'gpu_vram': 'GPU VRAM', 'disk_free': 'Free',
        'of_total': 'of {tot}G', 'util': 'Smoothed', 'no_gpu': 'No NVIDIA GPU', 'sys_drive': 'System Drive',
        'c_free': '{d1} {gb}G free', 'syncing': 'Syncing...', 'all': 'All', 'open_orca': 'Open Orca',
        'l0_badge': '★ L0 Chief', 'l0_open': 'Open ›', 'l0_standby': 'Standing By', 'l0_working': 'Orchestrating',
        'l0_done': 'Report Ready', 'l0_default_sum': 'L0 Chief of Staff standing by · coordinating all agent teams',
        'kpi_work': 'Working', 'kpi_review': 'Review', 'kpi_done': 'Done', 'kpi_active': 'Active',
        'flow_title': 'Live Collab Flow Graph', 'flow_live': '● {n} Live Flows', 'flow_idle': '● Live Radar · 0 Flows',
        'flow_leg_dispatch': 'Dispatch', 'flow_leg_ask': 'Review/Ask', 'flow_leg_done': 'Deliver', 'flow_leg_sync': 'Sync',
        'flow_solo_msg': 'Agents are working independently · no cross-agent handoffs right now',
        'flow_quiet_msg': 'No live handoffs right now · all agents standing by',
        'flow_standby_foot': '● Strictly real-time dispatches & handoffs only (auto-clears on finish)',
        'flow_click_hint': 'Click any node to jump directly to its Orca chat',
        'sec_progress': 'Active Progress Stream (6 Cards)',
        'sec_progress_sub': 'Blue=Working · Amber=Review · Red=>{m}m Urgent · Click to Jump',
        'sec_progress_land': 'Active Progress (6 Cards)',
        'sec_progress_land_sub': 'Blue=Work · Amber=Review · Red=>{m}m Urgent',
        'sec_grid': '2×3 Equal Panorama Grid (5 Custom Groups + Action Inbox)',
        'sec_grid_sub': 'Clean Lead badges (neutral at rest) · Cell #6 sorted by Urgent > Review > Done > Today',
        'sec_grid_land': '2×3 Equal Panorama & Action Inbox',
        'sec_grid_land_sub': '5 equal team groups + priority Action Inbox',
        'inbox_title': 'Action Inbox · Today', 'inbox_today': 'Delivered', 'inbox_empty': 'Inbox zero · all agents calm',
        'lead_tag': 'Lead',
        'urgent': 'Urgent {m}m', 'stuck': 'Stuck', 'needs_you': 'Needs You',
        'working': 'Working', 'completed': 'Done', 'recent': 'Recent', 'resting': 'Resting',
        'cnt_urgent': 'Urgent {n}', 'cnt_review': 'Review {n}', 'cnt_work': 'Working {n}',
        'cnt_done': 'Done {n}', 'cnt_rest': 'Rest {n}',
        'room_more': '{shown}/{tot} shown · click [{s}] for all',
        'room_all': 'All {tot} agents · click to jump',
        'demo_click': 'Demo Mode: jumps to [{b}] chat in live Orca mode',
        'focusing': 'Focusing [{b}] in Orca...', 'focused': 'Switched to [{b}]',
        'weekdays': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        'standby': 'Standing by at workstation', 'collab_fallback': 'Handling peer agent handoff...',
        'memo_title': 'Quick Memo', 'memo_clear': 'Clear Done', 'memo_placeholder': 'Quick note, press Enter...',
        'memo_pending': '{n} open', 'memo_all_clear': 'All clear',
        'memo_empty': 'No notes yet · press Enter to add\nSupports external AI hot-reload',
    },
}

DEFAULT_ZH_DEPTS = [
    {'name': '核心工作室', 'short': '工作室', 'lead': '星图总管',
     'members': ['星图总管', '像素设计', '代码工匠', '架构评审', '运维守卫', '测试先锋']},
    {'name': '效率管家', 'short': '效率', 'lead': '效率小助',
     'members': ['效率小助', '文件管家', '文档编排', '日程同步', '安全巡检', '纪要官']},
    {'name': '产品矩阵', 'short': '产品', 'lead': '产品规划',
     'members': ['产品规划', '晴雨气象', '日程清单', '剪贴工具', '资产账本', '专注时钟']},
    {'name': '科研实验室', 'short': '科研', 'lead': '课题总管',
     'members': ['课题总管', '学术导师', '论文撰稿', '审稿核验']},
    {'name': '创意工坊', 'short': '创意', 'lead': '三维工坊',
     'members': ['三维工坊', '视觉导演', '增长运营', '开源发布']},
]

DEFAULT_EN_DEPTS = [
    {'name': 'Core Studio', 'short': 'Core', 'lead': 'Atlas',
     'members': ['Atlas', 'Pixel', 'Cipher', 'Vector', 'Pulse', 'Prism']},
    {'name': 'Productivity', 'short': 'Tools', 'lead': 'Relay',
     'members': ['Relay', 'Tidy', 'Scribe', 'Sync', 'Vault', 'Echo']},
    {'name': 'App Matrix', 'short': 'Apps', 'lead': 'Planner',
     'members': ['Planner', 'SkyCast', 'TaskFlow', 'ClipBox', 'Ledger', 'FocusLock']},
    {'name': 'Research Lab', 'short': 'Lab', 'lead': 'Kepler',
     'members': ['Kepler', 'Mentor', 'Draft', 'Review']},
    {'name': 'Creative Lab', 'short': 'Studio', 'lead': 'Forge',
     'members': ['Forge', 'Director', 'Growth', 'Release']},
]


def load_config(config_path=None):
    candidates = [Path(config_path)] if config_path else [BASE_DIR / 'config.json', BASE_DIR / 'config.example.json']
    for p in candidates:
        if p.exists():
            try:
                return json.loads(p.read_text(encoding='utf-8'))
            except Exception:
                pass
    return {'mode': 'auto', 'lang': 'zh', 'display': {}, 'hardware': {}, 'weather': {}, 'orca': {}, 'departments': DEFAULT_ZH_DEPTS}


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
            'primary': bool(mi.dwFlags & 1), 'portrait': (r.bottom - r.top) > (r.right - r.left),
        })
        return 1

    user32.EnumDisplayMonitors(0, 0, PROC(cb), 0)
    if not mons:
        mons.append({'x': 0, 'y': 0, 'w': 1920, 'h': 1080, 'wx': 0, 'wy': 0, 'ww': 1920, 'wh': 1040, 'primary': True, 'portrait': False})
    return mons


def select_monitor(monitor_spec, orientation_spec):
    mons = enumerate_monitors()
    spec = str(monitor_spec or 'auto').lower()
    if spec.isdigit() and 0 <= int(spec) < len(mons):
        return mons[int(spec)]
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
    for m in mons:
        if m['portrait']:
            return m
    for m in mons:
        if m['primary']:
            return m
    return mons[0]


def compute_geometry(mon, disp_cfg, orient_override=None, pos_override=None):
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
            y, h = wy + my, max(1100, wh - 2 * my)
        else:
            top_pad = top_rows * 98 + 4
            y, h = wy + top_pad, max(1000, wh - top_pad - my)
        x = wx + (ww - w) // 2
        return x, y, w, h, 'portrait'
    else:
        w_ratio = float(disp_cfg.get('landscape_width_ratio', 0.82))
        h_ratio = float(disp_cfg.get('landscape_height_ratio', 0.88))
        if pos == 'full':
            w, h = max(1340, min(2200, ww - 2 * mx)), max(780, min(1240, wh - 2 * my))
            x, y = wx + (ww - w) // 2, wy + (wh - h) // 2
        elif pos == 'left':
            w, h = max(1300, min(1860, ww - 2 * mx, int(ww * w_ratio))), max(780, min(1040, wh - 2 * my, int(wh * h_ratio)))
            x, y = wx + mx, wy + (wh - h) // 2
        elif pos == 'bottom':
            w, h = max(1340, min(2040, ww - 2 * mx, int(ww * 0.90))), max(760, min(980, wh - 2 * my, int(wh * 0.80)))
            x, y = wx + (ww - w) // 2, wy + wh - h - my
        else:
            w, h = max(1300, min(1860, ww - 2 * mx, int(ww * w_ratio))), max(780, min(1040, wh - 2 * my, int(wh * h_ratio)))
            x, y = wx + ww - w - mx, wy + (wh - h) // 2
        return x, y, w, h, 'landscape'


def find_desktop_owner_hwnd():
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
    set_lp = getattr(user32, 'SetWindowLongPtrW', user32.SetWindowLongW)
    set_lp.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
    set_lp.restype = ctypes.c_void_p
    ex = user32.GetWindowLongW(hwnd, -20)
    ex = (ex | 0x00000080) & ~0x00040000 & ~0x08000000
    user32.SetWindowLongW(hwnd, -20, ex)
    owner = find_desktop_owner_hwnd()
    if owner:
        set_lp(ctypes.c_void_p(hwnd), -8, ctypes.c_void_p(owner))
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


def focus_bot_in_orca(bot_name, orca_cli='orca', demo_mode=False, strings=None, on_status=None):
    st = strings or I18N['zh']
    if demo_mode:
        if on_status:
            on_status(st['demo_click'].format(b=bot_name))
        return

    def run():
        if on_status:
            on_status(st['focusing'].format(b=bot_name))
        chat_id = _bot_chat_cache.get(bot_name)
        try:
            if not chat_id:
                r = subprocess.run(
                    [orca_cli, 'bot', 'chats', '--bot', bot_name, '--json'],
                    capture_output=True, text=True, encoding='utf-8', errors='replace',
                    timeout=5, creationflags=0x08000000,
                )
                if r.returncode == 0 and r.stdout.strip():
                    chats = (json.loads(r.stdout).get('result') or {}).get('chats') or []
                    open_c = [c for c in chats if not c.get('closed')]
                    pick = next((c for c in open_c if c.get('home')), None) or (
                        sorted(open_c, key=lambda x: -(x.get('lastActivityAt') or 0))[0] if open_c else None
                    )
                    if pick and pick.get('id'):
                        chat_id = pick['id']
                        _bot_chat_cache[bot_name] = chat_id
            if chat_id:
                r2 = subprocess.run(
                    [orca_cli, 'bot', 'chats', 'open', chat_id, '--bot', bot_name, '--focus'],
                    capture_output=True, text=True, encoding='utf-8', errors='replace',
                    timeout=5, creationflags=0x08000000,
                )
                if r2.returncode == 0:
                    bring_orca_to_front()
                    if on_status:
                        on_status(st['focused'].format(b=bot_name))
                    return
                _bot_chat_cache.pop(bot_name, None)
            subprocess.Popen([orca_cli, 'open', '--new-window', '--bot', bot_name], creationflags=0x08000000)
        except Exception:
            bring_orca_to_front()

    threading.Thread(target=run, daemon=True).start()


def format_rel_time(ts_ms, lang='zh'):
    if not ts_ms:
        return ''
    ts_s = ts_ms / 1000.0 if ts_ms > 1e12 else float(ts_ms)
    diff = max(0, int(time.time() - ts_s))
    if lang == 'zh':
        if diff < 60:
            return '刚刚'
        if diff < 3600:
            return f'{diff // 60}分钟前'
        if diff < 86400:
            return f'{diff // 3600}小时前'
        return f'{diff // 86400}天前'
    else:
        if diff < 60:
            return 'just now'
        if diff < 3600:
            return f'{diff // 60}m ago'
        if diff < 86400:
            return f'{diff // 3600}h ago'
        return f'{diff // 86400}d ago'


def _orca_appdata_dir():
    appdata = os.environ.get('APPDATA')
    if appdata:
        p = Path(appdata) / 'orca'
        if p.exists():
            return p
    return Path.home() / '.orca'


def load_orca_sidebar_folders():
    """Optionally read local Orca sidebar folder groupings (strictly read-only, zero hardcoded paths)."""
    try:
        bots_root = Path.home() / '.orca' / 'bots'
        id_to_name = {}
        if bots_root.exists():
            for bd in bots_root.iterdir():
                bj = bd / 'bot.json'
                if bj.exists():
                    try:
                        info = json.loads(bj.read_text(encoding='utf-8'))
                        bid, bname = info.get('id'), info.get('name')
                        if bid and bname:
                            id_to_name[bid] = bname
                    except Exception:
                        pass
        state_file = _orca_appdata_dir() / 'app-state.json'
        if not state_file.exists():
            return None
        state = json.loads(state_file.read_text(encoding='utf-8', errors='replace'))
        folders = state.get('botSidebarFolders') or (state.get('ui') or {}).get('botSidebarFolders')
        if not isinstance(folders, list) or not folders:
            return None
        result = []
        for f in folders:
            fname = (f.get('name') or '').strip()
            bids = f.get('botIds') or []
            members = [id_to_name[bid] for bid in bids if bid in id_to_name]
            if fname and members:
                result.append({
                    'name': fname,
                    'short': fname[:4],
                    'lead': members[0],
                    'members': members,
                })
        return result[:5] if result else None
    except Exception:
        return None


def load_realtime_orca_flows(lang='zh'):
    """
    Strictly real-time read-only Orca orchestration reader:
    - Reads local %APPDATA%/orca/orchestration.db + agent-session-domain.db in read-only URI mode.
    - Returns ONLY currently running worker dispatches and open peer bot requests (ZERO past history!).
    """
    orca_dir = _orca_appdata_dir()
    orch_db = orca_dir / 'orchestration.db'
    sess_db = orca_dir / 'agent-session-domain.db'
    if not orch_db.exists():
        return []

    bot_dir_to_name = {}
    bots_root = Path.home() / '.orca' / 'bots'
    if bots_root.exists():
        for bd in bots_root.iterdir():
            bj = bd / 'bot.json'
            if bj.exists():
                try:
                    nm = json.loads(bj.read_text(encoding='utf-8')).get('name')
                    if nm:
                        bot_dir_to_name[str(bd).replace('\\', '/').lower()] = nm
                except Exception:
                    pass

    sess_to_bot = {}
    if sess_db.exists():
        try:
            con_s = sqlite3.connect(f'{sess_db.as_uri()}?mode=ro', uri=True, timeout=0.6)
            for sid, ldir in con_s.execute('SELECT session_id, launch_directory FROM agent_session_records'):
                if sid and ldir:
                    bn = bot_dir_to_name.get(str(ldir).replace('\\', '/').lower())
                    if bn:
                        sess_to_bot[sid] = bn
                        sess_to_bot[f'orca_session_id:{sid}'] = bn
            con_s.close()
        except Exception:
            pass

    edges = []
    seen = set()
    try:
        con = sqlite3.connect(f'{orch_db.as_uri()}?mode=ro', uri=True, timeout=0.6)
        # 1) Live running worker dispatches
        try:
            rows = con.execute("""
                SELECT dc.creator_orca_session_id, wd.worktree_name, wd.spec, wd.stage
                FROM worker_dispatches wd
                LEFT JOIN dispatch_contexts dc ON dc.dispatch_id = wd.dispatch_id
                WHERE wd.completed_at IS NULL
                  AND COALESCE(wd.state, '') NOT IN ('stopped', 'failed', 'succeeded')
                  AND COALESCE(wd.stage, '') != 'settled'
                ORDER BY wd.created_at DESC
                LIMIT 6
            """).fetchall()
            for creator_sid, wt_name, spec, stage in rows:
                src = sess_to_bot.get(creator_sid) or sess_to_bot.get(f'orca_session_id:{creator_sid}')
                if not src:
                    continue
                dst_label = f'⚡ {(wt_name or "Worker")[:10]}'
                key = (src, dst_label)
                if key in seen:
                    continue
                seen.add(key)
                verb = '派工' if lang == 'zh' else 'Dispatch'
                topic = clean_summary(spec or '', limit=44, strings=I18N[lang])
                edges.append((src, dst_label, verb, topic, '#3AA2FF', True))
        except Exception:
            pass

        # 2) Open peer bot-to-bot requests
        try:
            rows = con.execute("""
                SELECT from_agent, to_agent, kind, subject
                FROM open_bot_requests
                ORDER BY created_at DESC
                LIMIT 6
            """).fetchall()
            for fa, ta, kind, subj in rows:
                src = sess_to_bot.get(fa) or (fa.split(':', 1)[-1] if fa and fa.startswith('bot:') else None)
                dst = sess_to_bot.get(ta) or (ta.split(':', 1)[-1] if ta and ta.startswith('bot:') else None)
                if not src or not dst or src == dst:
                    continue
                key = (src, dst)
                if key in seen:
                    continue
                seen.add(key)
                is_q = (kind == 'question')
                verb = ('询问' if is_q else '派活') if lang == 'zh' else ('Ask' if is_q else 'Handoff')
                col = '#F59E0B' if is_q else '#3AA2FF'
                topic = clean_summary(subj or '', limit=44, strings=I18N[lang])
                edges.append((src, dst, verb, topic, col, True))
        except Exception:
            pass
        con.close()
    except Exception:
        pass
    return edges[:4]


def collect_orca_native(orca_cli='orca', lang='zh'):
    """
    Zero-bridge native Orca collector: reads `orca worktree ps --json` and `~/.orca/bots/*/bot.json`
    directly so ANY Orca user gets live agent status out-of-the-box without extra bridge servers.
    """
    if not shutil.which(orca_cli) and not os.path.exists(orca_cli):
        return None
    try:
        r = subprocess.run(
            [orca_cli, 'worktree', 'ps', '--json'],
            capture_output=True, text=True, encoding='utf-8', errors='replace',
            timeout=6, creationflags=0x08000000,
        )
        if r.returncode != 0 or not r.stdout.strip():
            return None
        raw = json.loads(r.stdout)
        items = raw if isinstance(raw, list) else (raw.get('worktrees') or (raw.get('result') or {}).get('worktrees') or [])

        bot_avatars = {}
        bots_root = Path.home() / '.orca' / 'bots'
        if bots_root.exists():
            for bd in bots_root.iterdir():
                bj = bd / 'bot.json'
                if bj.exists():
                    try:
                        bn = json.loads(bj.read_text(encoding='utf-8')).get('name')
                        av = bd / 'avatar.png'
                        if bn and av.exists():
                            bot_avatars[bn] = str(av)
                    except Exception:
                        pass

        employees = []
        seen = set()
        for w in items:
            bot = w.get('botName') or w.get('homeOfBot') or (w.get('displayName') if w.get('kind') == 'botHome' else None)
            if not bot or bot in seen:
                continue
            seen.add(bot)
            agents = w.get('agents') or []
            working = any((a.get('state') == 'working' or a.get('status') == 'working') for a in agents)
            unread = bool(w.get('unread'))
            last_ts = w.get('lastActivityAt') or 0
            summary = ''
            for a in agents:
                if a.get('lastSaid'):
                    summary = a['lastSaid']
                    break
                if a.get('lastAsked'):
                    summary = a['lastAsked']
            st = 'working' if working else ('done_unread' if unread else 'idle')
            employees.append({
                'bot': bot, 'status': st, 'last_ts': last_ts,
                'rel_time': format_rel_time(last_ts, lang),
                'avatar_path': bot_avatars.get(bot, ''),
                'summary': summary or I18N[lang]['standby'],
            })
        if employees:
            return {'employees': employees, 'live_flows': load_realtime_orca_flows(lang)}
    except Exception:
        pass
    return None


def build_demo_payload(lang='zh'):
    """100% fictional bilingual demo data — zero personal info, zero real internal agents."""
    now_ms = int(time.time() * 1000)
    if lang == 'zh':
        return {
            'weather_city': '上海', 'weather_temp': 18.6, 'weather_name': '多云',
            'chief_agent': '总参谋·星核',
            'live_flows': [
                ('总参谋·星核', '星图总管', '派活', '核对 v2.0 发版清单并拉通全组终审回归', '#3AA2FF', True),
                ('文档编排', '星图总管', '交差', '中英双语 README 与一键安装指南已定稿', '#34D399', True),
                ('星图总管', '像素设计', '评审', '复核横竖屏 2×3 网格对比度与字体清晰度', '#F59E0B', True),
                ('星图总管', '⚡ 渲染工位', '派工', '运行多屏混 DPI 端到端冒烟与硬钉自愈校验', '#3AA2FF', True),
            ],
            'employees': [
                {'bot': '总参谋·星核', 'status': 'working', 'last_ts': now_ms - 40000, 'rel_time': '刚刚',
                 'summary': '已巡检全部 5 个自定义团队，星图总管与代码工匠正并行推进 v2.0 发版回归，1 项发布审批待你拍板。'},
                {'bot': '星图总管', 'status': 'needs_you', 'last_ts': now_ms - 5 * 60000, 'rel_time': '5分钟前',
                 'summary': '待你拍板：v2.0 桌面工位台已完成横竖屏验收与脱敏复核，是否立即发布 Release？'},
                {'bot': '效率小助', 'status': 'needs_you', 'last_ts': now_ms - 1 * 60000, 'rel_time': '1分钟前',
                 'summary': '待你确认：检测到本地有 14.2 GB 历史构建缓存可安全清理，确认后一键腾空。'},
                {'bot': '像素设计', 'status': 'working', 'last_ts': now_ms - 25000, 'rel_time': '刚刚',
                 'summary': '正在微调曜石黑金卡片顶部高光与 56×56 矢量天气图标，同步校验暗屏对比度。'},
                {'bot': '代码工匠', 'status': 'working', 'last_ts': now_ms - 90000, 'rel_time': '1分钟前',
                 'summary': '正在执行 CPU 五点去尖峰平滑测试与随手清单外部热刷新并发校验。'},
                {'bot': '三维工坊', 'status': 'working', 'last_ts': now_ms - 180000, 'rel_time': '3分钟前',
                 'summary': '正在云端渲染 4K 横屏与竖屏演示预览片，预计 2 分钟后回传高清成品。'},
                {'bot': '文件管家', 'status': 'done_unread', 'last_ts': now_ms - 150000, 'rel_time': '2分钟前',
                 'summary': '已把顶部 3 排快捷方式整理为单行名并腾出右上随手清单区，零断链。'},
                {'bot': '课题总管', 'status': 'done_unread', 'last_ts': now_ms - 360000, 'rel_time': '6分钟前',
                 'summary': '12 组对照实验已全部跑通，已自动生成论文级矢量图表与对比汇总表。'},
                {'bot': '文档编排', 'status': 'done_unread', 'last_ts': now_ms - 480000, 'rel_time': '8分钟前',
                 'summary': '中英双语说明文档与 AI 一句话安装手册已全部同步更新完毕。'},
                {'bot': '架构评审', 'status': 'idle', 'last_ts': now_ms - 22 * 60000, 'rel_time': '22分钟前', 'summary': '代码安全与脱敏门禁全部绿灯通过'},
                {'bot': '运维守卫', 'status': 'idle', 'last_ts': now_ms - 34 * 60000, 'rel_time': '34分钟前', 'summary': '本地守护进程与心跳自愈运行稳定'},
                {'bot': '测试先锋', 'status': 'idle', 'last_ts': now_ms - 42 * 60000, 'rel_time': '42分钟前', 'summary': '端到端回归测试 24/24 全部通过'},
                {'bot': '日程同步', 'status': 'idle', 'last_ts': now_ms - 48 * 60000, 'rel_time': '48分钟前', 'summary': '本周关键里程碑已同步至桌面清单'},
                {'bot': '安全巡检', 'status': 'idle', 'last_ts': now_ms - 64 * 60000, 'rel_time': '1小时前', 'summary': '零硬编码路径与零凭据泄露扫描通过'},
                {'bot': '纪要官',   'status': 'idle', 'last_ts': now_ms - 90 * 60000, 'rel_time': '1小时前', 'summary': '本周研发周报与复盘纪要已归档'},
                {'bot': '产品规划', 'status': 'idle', 'last_ts': now_ms - 55 * 60000, 'rel_time': '55分钟前', 'summary': '下月路线图与 2×3 模块扩展草案已定'},
                {'bot': '晴雨气象', 'status': 'idle', 'last_ts': now_ms - 70 * 60000, 'rel_time': '1小时前', 'summary': 'Open-Meteo 矢量天气码映射校验完毕'},
                {'bot': '日程清单', 'status': 'idle', 'last_ts': now_ms - 82 * 60000, 'rel_time': '1小时前', 'summary': '随手清单热刷新兼容测试全部通过'},
                {'bot': '剪贴工具', 'status': 'idle', 'last_ts': now_ms - 95 * 60000, 'rel_time': '1小时前', 'summary': '跨端剪贴板同步延迟已降至 120ms'},
                {'bot': '资产账本', 'status': 'idle', 'last_ts': now_ms - 110 * 60000, 'rel_time': '2小时前', 'summary': '月度预算报表模板已校对完毕'},
                {'bot': '专注时钟', 'status': 'idle', 'last_ts': now_ms - 130 * 60000, 'rel_time': '2小时前', 'summary': '番茄专注音效包已压缩至 1.8 MB'},
                {'bot': '学术导师', 'status': 'idle', 'last_ts': now_ms - 85 * 60000, 'rel_time': '1小时前', 'summary': '已批注实验方法章节结构优化建议'},
                {'bot': '论文撰稿', 'status': 'idle', 'last_ts': now_ms - 115 * 60000, 'rel_time': '2小时前', 'summary': '已完成引言与相关工作初稿润色'},
                {'bot': '审稿核验', 'status': 'idle', 'last_ts': now_ms - 145 * 60000, 'rel_time': '2小时前', 'summary': '全部参考文献 BibTeX 格式已核验'},
                {'bot': '视觉导演', 'status': 'idle', 'last_ts': now_ms - 92 * 60000, 'rel_time': '1小时前', 'summary': '分镜脚本与演示节奏已最终定版'},
                {'bot': '增长运营', 'status': 'idle', 'last_ts': now_ms - 125 * 60000, 'rel_time': '2小时前', 'summary': '开源发版公告与社区帖文案已就绪'},
                {'bot': '开源发布', 'status': 'idle', 'last_ts': now_ms - 60 * 60000, 'rel_time': '1小时前', 'summary': 'MIT 协议头与 Release Notes 已备齐'},
            ],
        }
    return {
        'weather_city': 'San Francisco', 'weather_temp': 16.4, 'weather_name': 'Cloudy',
        'chief_agent': 'Core Chief',
        'live_flows': [
            ('Core Chief', 'Atlas', 'Dispatch', 'Coordinate v2.0 release checklist & final QA sweep', '#3AA2FF', True),
            ('Scribe', 'Atlas', 'Deliver', 'Bilingual README & AI 1-click setup playbook ready', '#34D399', True),
            ('Atlas', 'Pixel', 'Review', 'Verify 2x3 equal grid contrast & typography polish', '#F59E0B', True),
            ('Atlas', '⚡ Build-01', 'Spawn', 'Run mixed-DPI & Win32 desktop-pin regression tests', '#3AA2FF', True),
        ],
        'employees': [
            {'bot': 'Core Chief', 'status': 'working', 'last_ts': now_ms - 35000, 'rel_time': 'just now',
             'summary': 'Monitoring all 5 custom teams; Atlas & Cipher are running final v2.0 checks with 1 release approval queued.'},
            {'bot': 'Atlas', 'status': 'needs_you', 'last_ts': now_ms - 5 * 60000, 'rel_time': '5m ago',
             'summary': 'Needs approval: v2.0 desktop studio passed all checks — ready to tag & publish GitHub Release?'},
            {'bot': 'Relay', 'status': 'needs_you', 'last_ts': now_ms - 1 * 60000, 'rel_time': '1m ago',
             'summary': 'Needs approval: Found 14.2 GB of stale build caches safe to archive and clean.'},
            {'bot': 'Pixel', 'status': 'working', 'last_ts': now_ms - 20000, 'rel_time': 'just now',
             'summary': 'Polishing obsidian-gold glass highlights and 56x56 crisp vector weather icons.'},
            {'bot': 'Cipher', 'status': 'working', 'last_ts': now_ms - 85000, 'rel_time': '1m ago',
             'summary': 'Verifying 5-sample smoothed CPU ring and hot-reloading quick memo atomic writes.'},
            {'bot': 'Forge', 'status': 'working', 'last_ts': now_ms - 190000, 'rel_time': '3m ago',
             'summary': 'Rendering 4K portrait & landscape product preview clips for v2.0 release notes.'},
            {'bot': 'Tidy', 'status': 'done_unread', 'last_ts': now_ms - 150000, 'rel_time': '2m ago',
             'summary': 'Aligned top 3 icon rows cleanly and carved out the top-right Quick Memo bay.'},
            {'bot': 'Kepler', 'status': 'done_unread', 'last_ts': now_ms - 360000, 'rel_time': '6m ago',
             'summary': 'All 12 ablation runs green — exported publication-ready vector figures & tables.'},
            {'bot': 'Scribe', 'status': 'done_unread', 'last_ts': now_ms - 480000, 'rel_time': '8m ago',
             'summary': 'Updated bilingual README, changelog, and AI 1-click setup playbook.'},
            {'bot': 'Vector',    'status': 'idle', 'last_ts': now_ms - 22 * 60000, 'rel_time': '22m ago', 'summary': 'Sanitization & security gates passed 100%'},
            {'bot': 'Pulse',     'status': 'idle', 'last_ts': now_ms - 34 * 60000, 'rel_time': '34m ago', 'summary': 'Desktop guard & heartbeat green (99.99%)'},
            {'bot': 'Prism',     'status': 'idle', 'last_ts': now_ms - 42 * 60000, 'rel_time': '42m ago', 'summary': 'End-to-end smoke tests 24/24 green'},
            {'bot': 'Sync',      'status': 'idle', 'last_ts': now_ms - 48 * 60000, 'rel_time': '48m ago', 'summary': 'Weekly milestones synced to desktop memo'},
            {'bot': 'Vault',     'status': 'idle', 'last_ts': now_ms - 64 * 60000, 'rel_time': '1h ago',  'summary': 'Zero secrets or local paths detected'},
            {'bot': 'Echo',      'status': 'idle', 'last_ts': now_ms - 90 * 60000, 'rel_time': '1h ago',  'summary': 'Archived weekly engineering digest'},
            {'bot': 'Planner',   'status': 'idle', 'last_ts': now_ms - 55 * 60000, 'rel_time': '55m ago', 'summary': 'Drafted v2.1 modular plugin roadmap'},
            {'bot': 'SkyCast',   'status': 'idle', 'last_ts': now_ms - 70 * 60000, 'rel_time': '1h ago',  'summary': 'Mapped all WMO weather codes to icons'},
            {'bot': 'TaskFlow',  'status': 'idle', 'last_ts': now_ms - 82 * 60000, 'rel_time': '1h ago',  'summary': 'Verified external memo hot-reload loop'},
            {'bot': 'ClipBox',   'status': 'idle', 'last_ts': now_ms - 95 * 60000, 'rel_time': '1h ago',  'summary': 'Reduced clipboard sync latency to 120ms'},
            {'bot': 'Ledger',    'status': 'idle', 'last_ts': now_ms - 110 * 60000, 'rel_time': '2h ago', 'summary': 'Verified monthly summary templates'},
            {'bot': 'FocusLock', 'status': 'idle', 'last_ts': now_ms - 130 * 60000, 'rel_time': '2h ago', 'summary': 'Optimized focus timer sound assets'},
            {'bot': 'Mentor',    'status': 'idle', 'last_ts': now_ms - 85 * 60000, 'rel_time': '1h ago',  'summary': 'Annotated methodology section draft'},
            {'bot': 'Draft',     'status': 'idle', 'last_ts': now_ms - 115 * 60000, 'rel_time': '2h ago', 'summary': 'Polished introduction & related work'},
            {'bot': 'Review',    'status': 'idle', 'last_ts': now_ms - 145 * 60000, 'rel_time': '2h ago', 'summary': 'Checked all BibTeX citation keys'},
            {'bot': 'Director',  'status': 'idle', 'last_ts': now_ms - 92 * 60000, 'rel_time': '1h ago',  'summary': 'Finalized demo video storyboard'},
            {'bot': 'Growth',    'status': 'idle', 'last_ts': now_ms - 125 * 60000, 'rel_time': '2h ago', 'summary': 'Drafted community launch post'},
            {'bot': 'Release',   'status': 'idle', 'last_ts': now_ms - 60 * 60000, 'rel_time': '1h ago',  'summary': 'Prepared MIT notice & release notes'},
        ],
    }


def clean_summary(raw, limit=92, strings=None):
    st = strings or I18N['zh']
    s = (raw or '').replace('\n', ' ').strip()
    if not s:
        return st['standby']
    if 'ORCASESSIONID' in s or 'From: ORCA' in s or '────' in s:
        m = re.search(r'Subject:\s*([^\n─]+)', raw or '')
        s = (('协作：' + m.group(1).strip()) if (m and m.group(1).strip()) else st['collab_fallback'])
    s = re.sub(r'[#*`]+', '', s)
    s = re.sub(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]+', '', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return (s[:limit - 1] + '…') if len(s) > limit else (s or st['standby'])


def get_needs_overdue_mins(emp):
    if emp.get('status') != 'needs_you':
        return 0.0
    ts = emp.get('last_ts')
    if not ts:
        return 0.0
    ts_ms = ts * 1000.0 if ts < 1e12 else float(ts)
    return max(0.0, (time.time() * 1000.0 - ts_ms) / 60000.0)


def wmo_code_to_name(code, lang='zh'):
    if code == 0:
        return '晴' if lang == 'zh' else 'Clear'
    if code in (1, 2):
        return '多云' if lang == 'zh' else 'Partly Cloudy'
    if code == 3:
        return '阴' if lang == 'zh' else 'Overcast'
    if code in (45, 48):
        return '雾' if lang == 'zh' else 'Fog'
    if code in (51, 53, 55, 61, 63, 65, 80, 81, 82):
        return '雨' if lang == 'zh' else 'Rain'
    if code in (71, 73, 75, 77, 85, 86):
        return '雪' if lang == 'zh' else 'Snow'
    if code in (95, 96, 99):
        return '雷阵雨' if lang == 'zh' else 'Thunderstorm'
    return '多云' if lang == 'zh' else 'Cloudy'


# ==================== AVATAR GENERATOR ====================
_avatar_cache = {}
_PALETTE = ['#2563EB', '#0EA5E9', '#10B981', '#8B5CF6', '#D97706', '#EC4899', '#14B8A6', '#6366F1']


def get_circle_pixmap(bot_name, fallback_path, avatars_dir, size, dimmed=False, is_chief=False):
    key = (bot_name, fallback_path or '', avatars_dir or '', size, dimmed, is_chief)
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
        p.setOpacity(0.58)
    clip = QPainterPath()
    clip.addEllipse(0, 0, size, size)
    p.setClipPath(clip)

    loaded = False
    if src:
        try:
            im = Image.open(src).convert('RGBA')
            w, h = im.size
            m = min(w, h)
            im = im.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2)).resize((size, size), Image.Resampling.LANCZOS)
            from PIL.ImageQt import ImageQt
            p.drawPixmap(0, 0, QPixmap.fromImage(ImageQt(im)))
            loaded = True
        except Exception:
            pass
    if not loaded:
        if is_chief:
            g = QLinearGradient(0, 0, size, size)
            g.setColorAt(0.0, QColor('#F5D78A'))
            g.setColorAt(0.5, QColor('#C7922E'))
            g.setColorAt(1.0, QColor('#5B3E0F'))
            p.fillRect(0, 0, size, size, QBrush(g))
            p.setPen(QColor('#FFFDF7'))
        else:
            base = QColor(_PALETTE[sum(ord(c) for c in (bot_name or 'A')) % len(_PALETTE)])
            g = QLinearGradient(0, 0, size, size)
            g.setColorAt(0.0, base.lighter(115))
            g.setColorAt(1.0, base.darker(155))
            p.fillRect(0, 0, size, size, QBrush(g))
            p.setPen(QColor('#F8FAFC'))
        p.setFont(ui_font(max(11, int(size * 0.36)), bold=True))
        clean_bn = (bot_name or '?').replace('总参谋·', '')
        initials = clean_bn[:2].upper() if (clean_bn and clean_bn[0].isascii()) else clean_bn[:2]
        p.drawText(0, 0, size, size, Qt.AlignCenter, initials)
    p.end()
    _avatar_cache[key] = pm
    return pm


# ==================== UI COMPONENTS ====================
class ObsidianGlassCard(QFrame):
    def __init__(self, radius=12, parent=None):
        super().__init__(parent)
        self._r = radius

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), self._r, self._r)
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor('#1C1A17'))
        grad.setColorAt(0.22, QColor('#15161A'))
        grad.setColorAt(1.0, QColor('#111216'))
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


# ==================== CRISP VECTOR WEATHER ICON WIDGET (56x56px, TRUE UNION) ====================
class WeatherIconWidget(QWidget):
    """Custom-painted Apple-style crisp vector weather icon using true geometric union (zero OddEven holes)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(56, 56)
        self.wname = '多云'

    def set_weather(self, wname: str):
        w = (wname or '').strip()
        if w != self.wname:
            self.wname = w
            self.update()

    def _cloud_path(self, cx, cy, scale):
        parts = []
        for x, y, rx, ry in [
            (cx - 2.2 * scale, cy - 3.0 * scale, 10.2 * scale, 10.2 * scale),
            (cx - 10.5 * scale, cy + 1.8 * scale, 7.6 * scale, 7.2 * scale),
            (cx + 8.8 * scale, cy + 2.2 * scale, 7.2 * scale, 6.8 * scale),
        ]:
            sub = QPainterPath()
            sub.addEllipse(QPointF(x, y), rx, ry)
            parts.append(sub)
        base = QPainterPath()
        base.addRoundedRect(QRectF(cx - 16.8 * scale, cy + 0.8 * scale, 31.6 * scale, 8.8 * scale), 4.4 * scale, 4.4 * scale)
        parts.append(base)
        u = parts[0]
        for sub in parts[1:]:
            u = u.united(sub)
        u.setFillRule(Qt.WindingFill)
        return u

    def _draw_cloud(self, p, cx, cy, scale, col_top, col_bot, stroke_col=None):
        sh = self._cloud_path(cx, cy + 1.8 * scale, scale)
        p.setPen(Qt.NoPen)
        p.fillPath(sh, QColor(0, 0, 0, 75))
        path = self._cloud_path(cx, cy, scale)
        g = QLinearGradient(cx, cy - 13 * scale, cx, cy + 10 * scale)
        g.setColorAt(0.0, col_top)
        g.setColorAt(1.0, col_bot)
        p.fillPath(path, QBrush(g))
        if stroke_col:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(stroke_col, 0.9))
            p.drawPath(path)

    def _draw_sun(self, p, cx, cy, rad):
        rg = QRadialGradient(QPointF(cx, cy), rad * 1.95)
        rg.setColorAt(0.0, QColor(253, 224, 71, 88))
        rg.setColorAt(0.55, QColor(251, 191, 36, 36))
        rg.setColorAt(1.0, QColor(251, 191, 36, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(rg))
        p.drawEllipse(QPointF(cx, cy), rad * 1.95, rad * 1.95)
        p.setPen(QPen(QColor('#FDE047'), 2.1, Qt.SolidLine, Qt.RoundCap))
        for k in range(8):
            ang = k * (math.pi / 4.0)
            p.drawLine(
                QPointF(cx + math.cos(ang) * (rad + 2.6), cy + math.sin(ang) * (rad + 2.6)),
                QPointF(cx + math.cos(ang) * (rad + 5.8), cy + math.sin(ang) * (rad + 5.8)),
            )
        sg = QLinearGradient(cx - rad, cy - rad, cx + rad, cy + rad)
        sg.setColorAt(0.0, QColor('#FEF9C3'))
        sg.setColorAt(0.45, QColor('#FACC15'))
        sg.setColorAt(1.0, QColor('#F59E0B'))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(sg))
        p.drawEllipse(QPointF(cx, cy), rad, rad)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.setPen(QPen(QColor(243, 208, 120, 34), 1.0))
        p.setBrush(QColor(255, 255, 255, 11))
        p.drawRoundedRect(QRectF(1.0, 1.0, w - 2.0, h - 2.0), 12, 12)

        wn = self.wname.lower()
        if '雷' in wn or 'thunder' in wn:
            self._draw_cloud(p, 28, 22, 0.96, QColor('#E2E8F0'), QColor('#94A3B8'))
            bolt = QPainterPath()
            bolt.moveTo(29, 31); bolt.lineTo(23, 41); bolt.lineTo(28, 41); bolt.lineTo(25, 50); bolt.lineTo(35, 38); bolt.lineTo(30, 38); bolt.closeSubpath()
            p.setPen(Qt.NoPen)
            p.fillPath(bolt, QColor('#FACC15'))
        elif '雪' in wn or 'snow' in wn:
            self._draw_cloud(p, 28, 22, 0.96, QColor('#F1F5F9'), QColor('#CBD5E1'))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor('#E0F2FE'))
            for sx, sy in [(18, 41), (28, 45), (38, 41), (23, 49), (33, 49)]:
                p.drawEllipse(QPointF(sx, sy), 2.3, 2.3)
        elif '雨' in wn or 'rain' in wn or 'drizzle' in wn:
            self._draw_cloud(p, 28, 22, 0.96, QColor('#E2E8F0'), QColor('#94A3B8'))
            p.setPen(QPen(QColor('#38BDF8'), 2.4, Qt.SolidLine, Qt.RoundCap))
            for rx, ry in [(19, 38), (28, 40), (37, 38)]:
                p.drawLine(QPointF(rx, ry), QPointF(rx - 2.5, ry + 8.0))
        elif '雾' in wn or '霾' in wn or 'fog' in wn or 'mist' in wn:
            self._draw_cloud(p, 28, 20, 0.88, QColor('#E2E8F0'), QColor('#94A3B8'))
            p.setPen(QPen(QColor('#CBD5E1'), 2.3, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(14, 38), QPointF(42, 38))
            p.drawLine(QPointF(18, 44), QPointF(38, 44))
        elif ('晴' in wn and '云' not in wn and '阴' not in wn) or ('clear' in wn and 'cloud' not in wn) or ('sun' in wn and 'cloud' not in wn):
            self._draw_sun(p, 28, 28, 11.0)
        elif '阴' in wn or 'overcast' in wn:
            self._draw_cloud(p, 34, 24, 0.76, QColor('#CBD5E1'), QColor('#64748B'))
            self._draw_cloud(p, 25, 32, 0.96, QColor('#F8FAFC'), QColor('#CBD5E1'), QColor(255, 255, 255, 85))
        else:
            self._draw_sun(p, 36, 20, 8.2)
            self._draw_cloud(p, 25, 33, 0.96, QColor('#FFFFFF'), QColor('#D4E2F2'), QColor(255, 255, 255, 95))
        p.end()


# ==================== OPTIONAL COMPANION QUICK MEMO DOCK (HOT-RELOAD) ====================
class QuickMemoWindow(QWidget):
    """Optional obsidian-gold quick checklist with 2s (mtime_ns, size) external hot-reload & atomic .tmp writes."""
    def __init__(self, memo_path, strings, mon, width=360, height=284):
        super().__init__()
        self.memo_path = str(memo_path)
        self.st = strings
        self.setWindowTitle('OrcaQuickMemo')
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.win_w, self.win_h = width, height
        self.setFixedSize(self.win_w, self.win_h)
        self.move(mon['wx'] + mon['ww'] - self.win_w - 22, mon['wy'] + 4)

        self._last_sig = None
        self.items = self._load_items(update_sig=True)
        self._build_ui()
        self._render_list()

        self._watch_timer = QTimer(self)
        self._watch_timer.setInterval(2000)
        self._watch_timer.timeout.connect(self._poll_external_changes)
        self._watch_timer.start()

    def showEvent(self, event):
        super().showEvent(event)
        apply_desktop_widget_style(int(self.winId()))

    def sync_guard(self):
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

    def _file_sig(self):
        try:
            st = os.stat(self.memo_path)
            return (st.st_mtime_ns, st.st_size)
        except FileNotFoundError:
            return None
        except Exception:
            return self._last_sig

    def _load_items(self, update_sig=False):
        try:
            sig = self._file_sig()
            if sig is None:
                if update_sig:
                    self._last_sig = None
                return []
            with open(self.memo_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, list):
                if update_sig:
                    self._last_sig = sig
                return data
        except Exception:
            pass
        return None if not update_sig else []

    def _reload_if_external_changed(self):
        sig = self._file_sig()
        if sig == self._last_sig:
            return False
        if sig is None:
            self._last_sig = None
            self.items = []
            return True
        data = self._load_items(update_sig=False)
        if data is None:
            return False
        self._last_sig = sig
        self.items = data
        return True

    def _poll_external_changes(self):
        if self._reload_if_external_changed():
            self._render_list()

    def _save_items(self):
        tmp_path = self.memo_path + '.tmp'
        try:
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(self.items, f, ensure_ascii=False, indent=2)
                f.flush()
            os.replace(tmp_path, self.memo_path)
            self._last_sig = self._file_sig()
        except Exception:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except Exception:
                pass

    def _build_ui(self):
        self.setStyleSheet("""
            QWidget { font-family: "Noto Sans SC", "Microsoft YaHei UI", "Segoe UI"; font-weight: 500; color: #F2F6FC; }
            QLineEdit#MemoInput {
                background: rgba(16, 18, 24, 0.92); border: 1px solid rgba(243, 208, 120, 0.28);
                border-radius: 7px; padding: 4px 8px; font-size: 14px; color: #F8FAFC;
            }
            QLineEdit#MemoInput:focus { border-color: rgba(58, 162, 255, 0.78); }
            QPushButton#MemoAddBtn {
                background: rgba(58, 162, 255, 0.18); border: 1px solid rgba(58, 162, 255, 0.65);
                border-radius: 7px; color: #7CC7FF; font-size: 16px;
                min-width: 30px; max-width: 30px; min-height: 28px; max-height: 28px;
            }
            QPushButton#MemoAddBtn:hover { background: rgba(58, 162, 255, 0.34); color: #FFFFFF; }
            QPushButton#MemoClearBtn {
                background: rgba(34, 37, 46, 0.85); border: 1px solid rgba(255, 255, 255, 0.12);
                border-radius: 6px; color: #A8B4C8; font-size: 12px; padding: 2px 7px;
            }
            QPushButton#MemoClearBtn:hover { border-color: rgba(58, 162, 255, 0.55); color: #7CC7FF; }
            QScrollArea { background: transparent; border: none; }
            QScrollBar:vertical { background: transparent; width: 4px; margin: 2px 0; }
            QScrollBar::handle:vertical { background: rgba(255,255,255,0.18); border-radius: 2px; min-height: 20px; }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        card = ObsidianGlassCard(radius=10)
        card.setFixedSize(self.win_w, self.win_h)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(7)

        hr = QHBoxLayout(); hr.setSpacing(6)
        bar = QFrame(); bar.setFixedSize(3, 15); bar.setStyleSheet('background: #F0D48C; border: none; border-radius: 1px;')
        t = QLabel(self.st['memo_title']); t.setStyleSheet('font-size: 16px; font-weight: 500; color: #F8FAFC;')
        self.lbl_cnt = QLabel('')
        self.lbl_cnt.setStyleSheet('font-size: 13px; color: #9FAAC0;')
        btn_clr = QPushButton(self.st['memo_clear']); btn_clr.setObjectName('MemoClearBtn'); btn_clr.setCursor(QCursor(Qt.PointingHandCursor))
        btn_clr.clicked.connect(self._clear_done)
        hr.addWidget(bar); hr.addWidget(t); hr.addWidget(self.lbl_cnt); hr.addStretch(); hr.addWidget(btn_clr)
        cl.addLayout(hr)

        ir = QHBoxLayout(); ir.setSpacing(6)
        self.inp = QLineEdit(); self.inp.setObjectName('MemoInput')
        self.inp.setPlaceholderText(self.st['memo_placeholder'])
        self.inp.returnPressed.connect(self._add_from_input)
        btn_add = QPushButton('+'); btn_add.setObjectName('MemoAddBtn'); btn_add.setCursor(QCursor(Qt.PointingHandCursor))
        btn_add.clicked.connect(self._add_from_input)
        ir.addWidget(self.inp, 1); ir.addWidget(btn_add)
        cl.addLayout(ir)

        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list_host = QWidget(); self.list_host.setStyleSheet('background: transparent;')
        self.list_lay = QVBoxLayout(self.list_host); self.list_lay.setContentsMargins(0, 0, 2, 0); self.list_lay.setSpacing(5)
        self.scroll.setWidget(self.list_host)
        cl.addWidget(self.scroll, 1)
        root.addWidget(card)

    def _find_idx(self, item_id, fallback_idx):
        if item_id is not None:
            for i, it in enumerate(self.items):
                if it.get('id') == item_id:
                    return i
        return fallback_idx if 0 <= fallback_idx < len(self.items) else -1

    def _add_from_input(self):
        txt = self.inp.text().strip()
        if not txt:
            return
        self._reload_if_external_changed()
        self.items.insert(0, {'id': f'm_{int(time.time() * 1000)}', 'text': txt, 'done': False})
        self.inp.clear()
        self._save_items()
        self._render_list()

    def _toggle_item(self, item_id, fallback_idx):
        self._reload_if_external_changed()
        idx = self._find_idx(item_id, fallback_idx)
        if idx >= 0:
            self.items[idx]['done'] = not bool(self.items[idx].get('done'))
            self.items.sort(key=lambda x: (1 if x.get('done') else 0))
            self._save_items()
        self._render_list()

    def _del_item(self, item_id, fallback_idx):
        self._reload_if_external_changed()
        idx = self._find_idx(item_id, fallback_idx)
        if idx >= 0:
            self.items.pop(idx)
            self._save_items()
        self._render_list()

    def _clear_done(self):
        self._reload_if_external_changed()
        self.items = [x for x in self.items if not x.get('done')]
        self._save_items()
        self._render_list()

    def _render_list(self):
        while self.list_lay.count():
            it = self.list_lay.takeAt(0)
            if it.widget():
                it.widget().setParent(None)
                it.widget().deleteLater()
        pending = sum(1 for x in self.items if not x.get('done'))
        self.lbl_cnt.setText(self.st['memo_pending'].format(n=pending) if pending else self.st['memo_all_clear'])
        self.lbl_cnt.setStyleSheet(f'font-size: 13px; color: {"#7CC7FF" if pending else "#34D399"};')
        if not self.items:
            em = QLabel(self.st['memo_empty']); em.setAlignment(Qt.AlignCenter)
            em.setStyleSheet('font-size: 13px; color: #7C879B; padding: 34px 8px;')
            self.list_lay.addWidget(em); self.list_lay.addStretch(); return
        for idx, item in enumerate(self.items):
            done = bool(item.get('done'))
            item_id = item.get('id')
            row = QFrame()
            row.setStyleSheet(
                f"QFrame {{ background: {'rgba(22,24,30,0.55)' if done else 'rgba(28,31,40,0.88)'}; "
                f"border: 1px solid {'rgba(255,255,255,0.06)' if done else 'rgba(255,255,255,0.12)'}; border-radius: 7px; }}"
            )
            rl = QHBoxLayout(row); rl.setContentsMargins(7, 5, 6, 5); rl.setSpacing(6)
            chk = QPushButton('✓' if done else ''); chk.setFixedSize(19, 19); chk.setCursor(QCursor(Qt.PointingHandCursor))
            chk.setStyleSheet(
                'background: rgba(52,211,153,0.22); border: 1px solid #34D399; border-radius: 5px; color: #34D399; font-size: 12px;'
                if done else 'background: transparent; border: 1.5px solid rgba(124,199,255,0.65); border-radius: 5px;'
            )
            chk.clicked.connect(lambda _=False, iid=item_id, i=idx: self._toggle_item(iid, i))
            lbl = QLabel(item.get('text', '')); lbl.setWordWrap(True)
            lbl.setStyleSheet(
                'font-size: 14px; color: #6E788A; text-decoration: line-through; background: transparent; border: none;'
                if done else 'font-size: 14px; color: #EEF3FA; background: transparent; border: none;'
            )
            btn_x = QPushButton('×'); btn_x.setFixedSize(20, 20); btn_x.setCursor(QCursor(Qt.PointingHandCursor))
            btn_x.setStyleSheet('background: transparent; border: none; color: #6E788A; font-size: 15px;')
            btn_x.clicked.connect(lambda _=False, iid=item_id, i=idx: self._del_item(iid, i))
            rl.addWidget(chk, 0, Qt.AlignTop); rl.addWidget(lbl, 1); rl.addWidget(btn_x, 0, Qt.AlignTop)
            self.list_lay.addWidget(row)
        self.list_lay.addStretch()


class SemanticRingGauge(QWidget):
    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.setFixedHeight(68)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.title, self.target_ratio, self.cur_ratio, self.hero_text, self.sub_text, self.mode = title, 0.0, 0.0, '--', '', 'free'

    def set_data(self, ratio, hero_text, sub_text, mode='free', instant=False):
        self.target_ratio = max(0.0, min(1.0, float(ratio)))
        if instant:
            self.cur_ratio = self.target_ratio
        self.hero_text, self.sub_text, self.mode = hero_text, sub_text, mode
        self.update()

    def _health_color(self):
        if self.mode == 'free':
            return QColor('#EF4444') if self.target_ratio < 0.20 else (QColor('#F59E0B') if self.target_ratio < 0.35 else QColor('#22C55E'))
        return QColor('#EF4444') if self.target_ratio > 0.80 else (QColor('#F59E0B') if self.target_ratio > 0.55 else QColor('#22C55E'))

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
        p.setPen(QPen(QColor('#23252C'), stroke, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(rect, 0, 360 * 16)
        span = -int(round(self.cur_ratio * 360 * 16))
        if abs(span) > 4:
            p.setPen(QPen(self._health_color(), stroke, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 90 * 16, span)
        p.setFont(num_font(13, bold=True))
        p.setPen(QColor('#F5F8FC'))
        p.drawText(rect, Qt.AlignCenter, f'{int(round(self.cur_ratio * 100))}%')
        rx, rw = 66, self.width() - 68
        p.setFont(ui_font(13))
        p.setPen(QColor('#A3AEBF'))
        p.drawText(QRectF(rx, 3, rw, 18), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        p.setFont(num_font(19, bold=True))
        p.setPen(QColor('#F8FAFC'))
        p.drawText(QRectF(rx, 21, rw, 24), Qt.AlignLeft | Qt.AlignVCenter, self.hero_text)
        p.setFont(ui_font(12))
        p.setPen(QColor('#7F8A9C'))
        p.drawText(QRectF(rx, 46, rw, 18), Qt.AlignLeft | Qt.AlignVCenter, self.sub_text)
        p.end()


# ==================== FLAGSHIP L0 OBSIDIAN-GOLD EXECUTIVE COCKPIT ====================
class L0CommanderBanner(QWidget):
    """Obsidian-gold L0 Chief-of-Staff cockpit with rotating dual orbital halo, 2-3 line briefing & 4 live KPIs."""
    def __init__(self, emp, kpis, avatars_dir, strings, overdue_threshold=3.0, height=176, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.on_click_bot = on_click_bot
        self.kpis = kpis or {}
        self.st = strings
        self.hovered = False
        self.t = 0.0
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(QCursor(Qt.PointingHandCursor))

        self.bot = (emp or {}).get('bot', 'Core Chief')
        self.status = (emp or {}).get('status', 'idle')
        self.stuck = bool((emp or {}).get('stuck'))
        self.overdue_mins = get_needs_overdue_mins(emp or {})
        self.is_overdue = (self.status == 'needs_you' and self.overdue_mins >= overdue_threshold)
        self.rel_time = (emp or {}).get('rel_time', '')
        raw_txt = (emp or {}).get('summary') or (emp or {}).get('full_message') or strings['l0_default_sum']
        self.summary = clean_summary(raw_txt, limit=115, strings=strings)
        self.pm = get_circle_pixmap(self.bot, (emp or {}).get('avatar_path'), avatars_dir, 46, dimmed=False, is_chief=True)

    def set_time(self, t):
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
        w, h, st = self.width(), self.height(), self.st
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 11, 11)

        g = QLinearGradient(0, 0, w, h)
        if self.is_overdue or self.stuck:
            g.setColorAt(0.0, QColor('#36171C' if not self.hovered else '#441D24'))
            g.setColorAt(0.5, QColor('#1F161A'))
            g.setColorAt(1.0, QColor('#141418'))
            bd, st_c = QColor(239, 68, 68, 190), QColor('#EF4444')
            st_txt = st['urgent'].format(m=int(self.overdue_mins)) if self.is_overdue else st['stuck']
        elif self.status == 'needs_you':
            g.setColorAt(0.0, QColor('#332512' if not self.hovered else '#412F17'))
            g.setColorAt(0.5, QColor('#1E1A15'))
            g.setColorAt(1.0, QColor('#141518'))
            bd, st_c, st_txt = QColor(245, 158, 11, 170), QColor('#F59E0B'), st['needs_you']
        elif self.status == 'working':
            g.setColorAt(0.0, QColor('#1B2B40' if not self.hovered else '#233852'))
            g.setColorAt(0.45, QColor('#231E16'))
            g.setColorAt(1.0, QColor('#14151B'))
            bd, st_c, st_txt = QColor(243, 208, 120, 155 if not self.hovered else 215), QColor('#3AA2FF'), st['l0_working']
        elif self.status == 'done_unread':
            g.setColorAt(0.0, QColor('#162B22' if not self.hovered else '#1E382D'))
            g.setColorAt(0.5, QColor('#1E1B16'))
            g.setColorAt(1.0, QColor('#14151A'))
            bd, st_c, st_txt = QColor(52, 211, 153, 145), QColor('#34D399'), st['l0_done']
        else:
            g.setColorAt(0.0, QColor('#2D2417' if not self.hovered else '#382D1D'))
            g.setColorAt(0.46, QColor('#1A1817'))
            g.setColorAt(1.0, QColor('#13141A'))
            bd, st_c, st_txt = QColor(243, 208, 120, 125 if not self.hovered else 188), QColor('#E8C97E'), st['l0_standby']

        p.fillPath(path, QBrush(g))

        p.save()
        p.setClipPath(path)
        sx0 = (((self.t * 0.14) % 2.0) - 0.5) * w
        sh_g = QLinearGradient(sx0, 0, sx0 + w * 0.36, h * 0.55)
        sh_g.setColorAt(0.0, QColor(248, 224, 154, 0))
        sh_g.setColorAt(0.5, QColor(248, 224, 154, 18 if not self.hovered else 28))
        sh_g.setColorAt(1.0, QColor(248, 224, 154, 0))
        p.fillRect(rect, QBrush(sh_g))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(243, 208, 120, 14))
        p.drawEllipse(QPointF(42, 40), 50, 50)
        p.restore()

        p.setPen(QPen(bd, 1.15))
        p.drawPath(path)
        beam = QLinearGradient(16, 0, w - 16, 0)
        beam.setColorAt(0.0, QColor(248, 224, 154, 0))
        beam.setColorAt(0.3, QColor(248, 224, 154, 165))
        beam.setColorAt(0.75, QColor(248, 224, 154, 105))
        beam.setColorAt(1.0, QColor(248, 224, 154, 0))
        p.setPen(QPen(QBrush(beam), 1.4))
        p.drawLine(QPointF(16, 1.2), QPointF(w - 16, 1.2))

        av_x, av_y = 14, 11
        if self.status == 'working':
            av_y += int(round(math.sin(self.t * 2.2) * 1.3))
        outer_r = QRectF(av_x - 5.0, av_y - 5.0, 56.0, 56.0)
        p.setPen(QPen(QColor(243, 208, 120, 42), 1.0, Qt.DashLine))
        p.drawEllipse(outer_r)
        halo_r = QRectF(av_x - 2.5, av_y - 2.5, 51.0, 51.0)
        p.setPen(QPen(QColor(243, 208, 120, 82), 1.8))
        p.drawEllipse(halo_r)
        deg1 = int(((-self.t * (105.0 if self.status == 'working' else 34.0)) % 360.0) * 16)
        p.setPen(QPen(QColor('#3AA2FF' if self.status == 'working' else '#F5DC9B'), 2.4, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(halo_r, deg1, 118 * 16)
        deg2 = int(((self.t * 22.0) % 360.0) * 16)
        p.setPen(QPen(QColor(243, 208, 120, 120), 1.4, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(outer_r, deg2, 65 * 16)
        p.drawPixmap(av_x, av_y, self.pm)

        tx = 72
        btn_w, btn_h = 62, 24
        btn_r = QRectF(w - btn_w - 10, 10, btn_w, btn_h)
        p.setPen(QPen(QColor(243, 208, 120, 120 if not self.hovered else 205), 1.0))
        p.setBrush(QColor(243, 208, 120, 26 if not self.hovered else 48))
        p.drawRoundedRect(btn_r, 6, 6)
        p.setFont(ui_font(12))
        p.setPen(QColor('#F7DF9E'))
        p.drawText(btn_r, Qt.AlignCenter, st['l0_open'])

        p.setFont(ui_font(17, bold=True))
        p.setPen(QColor('#FCF8EE'))
        el_title = p.fontMetrics().elidedText(self.bot, Qt.ElideRight, max(70, int(w - tx - btn_w - 16)))
        p.drawText(QRectF(tx, 9, w - tx - btn_w - 14, 24), Qt.AlignLeft | Qt.AlignVCenter, el_title)

        p.setFont(ui_font(12))
        l0_txt = st['l0_badge']
        l0w = p.fontMetrics().horizontalAdvance(l0_txt) + 12
        g_pill = QLinearGradient(tx, 36, tx + l0w, 56)
        g_pill.setColorAt(0.0, QColor(245, 220, 155, 62))
        g_pill.setColorAt(1.0, QColor(196, 150, 58, 36))
        p.setPen(QPen(QColor(243, 208, 120, 150), 1.0))
        p.setBrush(QBrush(g_pill))
        p.drawRoundedRect(QRectF(tx, 36, l0w, 20), 5, 5)
        p.setPen(QColor('#F7DF9E'))
        p.drawText(QRectF(tx, 36, l0w, 20), Qt.AlignCenter, l0_txt)

        sx = tx + l0w + 6
        sw = p.fontMetrics().horizontalAdvance(st_txt) + 16
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(st_c.red(), st_c.green(), st_c.blue(), 38))
        p.drawRoundedRect(QRectF(sx, 36, sw, 20), 5, 5)
        p.setPen(st_c)
        p.drawText(QRectF(sx, 36, sw, 20), Qt.AlignCenter, f'● {st_txt}')

        tray_h = max(44, h - 118)
        tray_r = QRectF(12, 64, w - 24, tray_h)
        p.setPen(QPen(QColor(243, 208, 120, 30), 1.0))
        p.setBrush(QColor(15, 16, 22, 168))
        p.drawRoundedRect(tray_r, 8, 8)
        p.setFont(ui_font(14))
        p.setPen(QColor('#EEF4FC'))
        draw_elided_multiline(p, QRectF(20, 68, w - 40, tray_h - 6), self.summary, max_lines=2 if tray_h < 58 else 3)

        n_work = int(self.kpis.get('working', 0))
        n_over = int(self.kpis.get('overdue', 0))
        n_needs = int(self.kpis.get('needs', 0)) + n_over
        n_done = int(self.kpis.get('done_unread', 0))
        n_tot = int(self.kpis.get('total', 0))
        n_act = int(self.kpis.get('active', 0))
        kpi_defs = [
            (st['kpi_work'], str(n_work), '#3AA2FF' if n_work else '#A0AAB9'),
            (st['kpi_review'], str(n_needs), '#EF4444' if n_over else ('#F59E0B' if n_needs else '#34D399')),
            (st['kpi_done'], str(n_done), '#34D399' if n_done else '#A0AAB9'),
            (st['kpi_active'], f'{n_act}/{n_tot}', '#F0D48C'),
        ]
        gap = 6.0
        kw = (w - 24.0 - 3 * gap) / 4.0
        ky, kh = h - 46.0, 40.0
        for i, (klbl, kval, khex) in enumerate(kpi_defs):
            kx = 12.0 + i * (kw + gap)
            kc = QColor(khex)
            p.setPen(QPen(QColor(kc.red(), kc.green(), kc.blue(), 58), 1.0))
            p.setBrush(QColor(kc.red(), kc.green(), kc.blue(), 18))
            p.drawRoundedRect(QRectF(kx, ky, kw, kh), 7, 7)
            p.setFont(num_font(18, bold=True))
            p.setPen(kc)
            p.drawText(QRectF(kx, ky + 1, kw, 21), Qt.AlignCenter, kval)
            p.setFont(ui_font(12))
            p.setPen(QColor('#C0CBDC'))
            p.drawText(QRectF(kx, ky + 21, kw, 17), Qt.AlignCenter, klbl)
        p.end()


# ==================== FLAGSHIP LIVE COLLABORATION FLOW GRAPH ====================
class CollabFlowGraphCard(QWidget):
    """Architectural blueprint neural-flow canvas with glowing Bézier pipes, comet packets & radar standby."""
    def __init__(self, collab_links, emp_map, chief_name, avatars_dir, strings, height=176, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.on_click_bot = on_click_bot
        self.emp_map = emp_map or {}
        self.chief_name = chief_name
        self.st = strings
        self.t = 0.0
        self.hovered_bot = None
        self.node_rects = {}
        self.setFixedHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)

        self.edges = list(collab_links[:4])
        self.is_standby = not bool(self.edges)
        self.worker_parent = {}
        for src, dst, *_ in self.edges:
            if dst not in self.emp_map:
                self.worker_parent[dst] = src

        self.solo_active = [
            e.get('bot') for e in self.emp_map.values()
            if e.get('status') in ('working', 'needs_you') and e.get('bot')
        ][:4]

        self.pms = {}
        nodes_set = set(self.solo_active)
        for src, dst, *_ in self.edges:
            nodes_set.add(src)
            nodes_set.add(dst)
        for bn in nodes_set:
            if bn in self.emp_map:
                e = self.emp_map[bn]
                self.pms[bn] = get_circle_pixmap(bn, e.get('avatar_path'), avatars_dir, 24, dimmed=False, is_chief=(bn == chief_name))

    def set_time(self, t):
        self.t = t
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        hit = next((bn for bn, r in self.node_rects.items() if r.contains(pos)), None)
        if hit != self.hovered_bot:
            self.hovered_bot = hit
            self.setCursor(QCursor(Qt.PointingHandCursor if hit else Qt.ArrowCursor))
            self.update()

    def leaveEvent(self, e):
        if self.hovered_bot is not None:
            self.hovered_bot = None
            self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.on_click_bot:
            pos = e.position()
            for bn, r in self.node_rects.items():
                if r.contains(pos):
                    self.on_click_bot(self.worker_parent.get(bn, bn))
                    return

    def _bezier_pt(self, p0, c1, c2, p3, u):
        om = 1.0 - u
        return QPointF(
            (om ** 3) * p0.x() + 3 * (om ** 2) * u * c1.x() + 3 * om * (u ** 2) * c2.x() + (u ** 3) * p3.x(),
            (om ** 3) * p0.y() + 3 * (om ** 2) * u * c1.y() + 3 * om * (u ** 2) * c2.y() + (u ** 3) * p3.y(),
        )

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h, st = self.width(), self.height(), self.st
        rect = QRectF(0.5, 0.5, w - 1.0, h - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, 11, 11)

        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.0, QColor('#151822'))
        bg.setColorAt(0.5, QColor('#12141B'))
        bg.setColorAt(1.0, QColor('#101117'))
        p.fillPath(path, QBrush(bg))

        p.save()
        p.setClipPath(path)
        p.setPen(Qt.NoPen)
        g_blue = QLinearGradient(0, 32, w * 0.65, h)
        g_blue.setColorAt(0.0, QColor(58, 162, 255, 16))
        g_blue.setColorAt(1.0, QColor(58, 162, 255, 0))
        p.fillRect(QRectF(0, 32, w, h - 32), QBrush(g_blue))
        g_gold = QLinearGradient(w * 0.45, 32, w, h)
        g_gold.setColorAt(0.0, QColor(243, 208, 120, 0))
        g_gold.setColorAt(0.5, QColor(243, 208, 120, 12))
        g_gold.setColorAt(1.0, QColor(243, 208, 120, 0))
        p.fillRect(QRectF(0, 32, w, h - 32), QBrush(g_gold))
        p.setBrush(QColor(255, 255, 255, 13))
        for gx in range(18, w - 10, 22):
            for gy in range(38, h - 22, 22):
                p.drawEllipse(QPointF(gx, gy), 1.0, 1.0)
        p.restore()

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(96, 175, 255, 58 if not self.is_standby else 32), 1.05))
        p.drawPath(path)
        rim = QLinearGradient(20, 0, w - 20, 0)
        rim.setColorAt(0.0, QColor(58, 162, 255, 0))
        rim.setColorAt(0.32, QColor(96, 188, 255, 125))
        rim.setColorAt(0.68, QColor(243, 208, 120, 95))
        rim.setColorAt(1.0, QColor(243, 208, 120, 0))
        p.setPen(QPen(QBrush(rim), 1.3))
        p.drawLine(QPointF(20, 1.2), QPointF(w - 20, 1.2))

        p.setPen(Qt.NoPen)
        p.setBrush(QColor('#3AA2FF'))
        p.drawRoundedRect(QRectF(12, 9, 3, 15), 1.5, 1.5)
        p.setFont(ui_font(16))
        p.setPen(QColor('#F8FAFC'))
        title = st['flow_title']
        tw_t = p.fontMetrics().horizontalAdvance(title)
        p.drawText(QRectF(21, 5, tw_t + 8, 22), Qt.AlignLeft | Qt.AlignVCenter, title)

        live_cnt = len(self.edges)
        pill_txt = st['flow_live'].format(n=live_cnt) if live_cnt else st['flow_idle']
        pill_c = QColor('#34D399' if live_cnt else '#7CC7FF')
        p.setFont(ui_font(12))
        pw = p.fontMetrics().horizontalAdvance(pill_txt) + 14
        px_pill = 21 + tw_t + 10
        p.setBrush(QColor(pill_c.red(), pill_c.green(), pill_c.blue(), 28))
        p.setPen(QPen(QColor(pill_c.red(), pill_c.green(), pill_c.blue(), 86), 1.0))
        p.drawRoundedRect(QRectF(px_pill, 6, pw, 20), 10, 10)
        p.setPen(pill_c)
        p.drawText(QRectF(px_pill, 6, pw, 20), Qt.AlignCenter, pill_txt)

        if w >= 520:
            p.setFont(ui_font(12))
            legend = [
                (st['flow_leg_dispatch'], '#3AA2FF'), (st['flow_leg_ask'], '#F59E0B'),
                (st['flow_leg_done'], '#34D399'), (st['flow_leg_sync'], '#A78BFA'),
            ]
            lx = w - 12.0
            for lbl, hex_c in reversed(legend):
                tw = p.fontMetrics().horizontalAdvance(lbl)
                lx -= tw
                p.setPen(QColor('#B8C4D6'))
                p.drawText(QRectF(lx, 6, tw + 2, 20), Qt.AlignLeft | Qt.AlignVCenter, lbl)
                lx -= 9
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(hex_c))
                p.drawEllipse(QPointF(lx + 4, 16), 3.0, 3.0)
                lx -= 9

        p.setPen(QPen(QColor(255, 255, 255, 16), 1.0))
        p.drawLine(QPointF(12, 31), QPointF(w - 12, 31))

        if not self.edges:
            self.node_rects = {}
            cx, cy = w / 2.0, (32.0 + h - 22.0) / 2.0
            pulse = (self.t * 0.45) % 1.0
            for ring_r, base_a in [(24, 36), (44, 22), (66, 12)]:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(58, 162, 255, base_a), 1.0))
                p.drawEllipse(QPointF(cx, cy), ring_r, ring_r)
            p.setPen(QPen(QColor(58, 162, 255, int(115 * (1.0 - pulse))), 1.4))
            p.drawEllipse(QPointF(cx, cy), 12.0 + pulse * 56.0, 12.0 + pulse * 56.0)
            p.setFont(ui_font(14))
            p.setPen(QColor('#B8C4D6'))
            p.drawText(QRectF(20, cy - 12, w - 40, 24), Qt.AlignCenter, st['flow_solo_msg'] if self.solo_active else st['flow_quiet_msg'])
            p.setPen(QPen(QColor(255, 255, 255, 14), 1.0))
            p.drawLine(QPointF(12, h - 22), QPointF(w - 12, h - 22))
            p.setFont(ui_font(12))
            p.setPen(QColor('#8D99AE'))
            p.drawText(QRectF(16, h - 20, w - 32, 18), Qt.AlignLeft | Qt.AlignVCenter, st['flow_standby_foot'])
            p.end()
            return

        srcs, dsts, src_set, dst_set = [], [], set(), set()
        for s, d, *_ in self.edges:
            if s not in src_set:
                srcs.append(s); src_set.add(s)
            if d not in dst_set:
                dsts.append(d); dst_set.add(d)

        relays = [n for n in srcs if n in dst_set]
        left_nodes = [n for n in srcs if n not in relays]
        right_nodes = [n for n in dsts if n not in relays]
        if not left_nodes and relays:
            left_nodes = [relays.pop(0)]

        top_y, bot_y = 36.0, h - 23.0
        avail_h = bot_y - top_y
        node_h = 34.0
        self.node_rects = {}

        def place_column(nodes, cx, nw):
            n = len(nodes)
            if n == 0:
                return
            if n == 1:
                ys = [top_y + avail_h / 2.0]
            else:
                step = min(40.0, (avail_h - node_h) / max(1, n - 1))
                start_y = top_y + (avail_h - step * (n - 1)) / 2.0
                ys = [start_y + i * step for i in range(n)]
            for bn, cy in zip(nodes, ys):
                self.node_rects[bn] = QRectF(cx - nw / 2.0, cy - node_h / 2.0, nw, node_h)

        if relays:
            nw = min(152.0, (w - 156.0) / 3.0)
            place_column(left_nodes, 12.0 + nw / 2.0, nw)
            place_column(relays, w / 2.0, nw)
            place_column(right_nodes, w - 12.0 - nw / 2.0, nw)
        else:
            nw = min(184.0, w * 0.31)
            place_column(left_nodes, 14.0 + nw / 2.0, nw)
            right_nodes.sort(key=lambda dn: sum(self.node_rects[s].center().y() for s, d, *_ in self.edges if d == dn and s in self.node_rects) / max(1, sum(1 for s, d, *_ in self.edges if d == dn and s in self.node_rects)))
            place_column(right_nodes, w - 14.0 - nw / 2.0, nw)

        placed_badges = []
        active_ticker_edge = self.edges[0]
        for idx, (src, dst, verb, reason, col_hex, is_live) in enumerate(self.edges):
            rs, rd = self.node_rects.get(src), self.node_rects.get(dst)
            if not rs or not rd:
                continue
            is_focus = (self.hovered_bot is None) or (self.hovered_bot in (src, dst))
            if self.hovered_bot in (src, dst):
                active_ticker_edge = (src, dst, verb, reason, col_hex, is_live)
            c = QColor(col_hex or '#3AA2FF')
            if rs.center().x() <= rd.center().x():
                p0, p3 = QPointF(rs.right() + 2.0, rs.center().y()), QPointF(rd.left() - 4.0, rd.center().y())
            else:
                p0, p3 = QPointF(rs.left() - 2.0, rs.center().y()), QPointF(rd.right() + 4.0, rd.center().y())
            dx = p3.x() - p0.x()
            c1, c2 = QPointF(p0.x() + dx * 0.48, p0.y()), QPointF(p3.x() - dx * 0.48, p3.y())
            epath = QPainterPath(p0)
            epath.cubicTo(c1, c2, p3)
            am = 1.0 if is_focus else 0.28

            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), int(42 * am)), 7.5, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(epath)
            eg = QLinearGradient(p0, p3)
            eg.setColorAt(0.0, QColor(c.red(), c.green(), c.blue(), int(145 * am)))
            eg.setColorAt(0.55, QColor(c.red(), c.green(), c.blue(), int(240 * am)))
            eg.setColorAt(1.0, QColor(255, 255, 255, int(230 * am)))
            p.setPen(QPen(QBrush(eg), 2.2, Qt.SolidLine, Qt.RoundCap))
            p.drawPath(epath)

            p.setBrush(QColor('#11131A'))
            p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), int(215 * am)), 1.5))
            p.drawEllipse(p0, 2.8, 2.8)
            dir_sign = 1.0 if dx >= 0 else -1.0
            arr = QPainterPath()
            arr.moveTo(p3.x() + 2.0 * dir_sign, p3.y())
            arr.lineTo(p3.x() - 6.5 * dir_sign, p3.y() - 4.0)
            arr.lineTo(p3.x() - 5.0 * dir_sign, p3.y())
            arr.lineTo(p3.x() - 6.5 * dir_sign, p3.y() + 4.0)
            arr.closeSubpath()
            p.setPen(Qt.NoPen)
            p.fillPath(arr, QColor(c.red(), c.green(), c.blue(), int(245 * am)))

            if is_focus:
                u_head = (self.t * 0.50 + idx * 0.31) % 1.0
                for du, rad, al in [(0.09, 1.7, 55), (0.06, 2.2, 105), (0.03, 2.8, 165)]:
                    ut = u_head - du
                    if 0.02 <= ut <= 0.98:
                        p.setBrush(QColor(c.red(), c.green(), c.blue(), al))
                        p.drawEllipse(self._bezier_pt(p0, c1, c2, p3, ut), rad, rad)
                pt_h = self._bezier_pt(p0, c1, c2, p3, u_head)
                p.setBrush(QColor(c.red(), c.green(), c.blue(), 120))
                p.drawEllipse(pt_h, 5.0, 5.0)
                p.setBrush(QColor('#FFFFFF'))
                p.drawEllipse(pt_h, 2.3, 2.3)

            p.setFont(ui_font(12))
            vtxt = f'{verb} ›'
            vw, vh = p.fontMetrics().horizontalAdvance(vtxt) + 12, 20.0
            mid_pt = self._bezier_pt(p0, c1, c2, p3, 0.50)
            vr = QRectF(mid_pt.x() - vw / 2.0, mid_pt.y() - vh / 2.0, vw, vh)
            for other_vr in placed_badges:
                if vr.intersects(other_vr.adjusted(-3, -2, 3, 2)):
                    mid_pt = self._bezier_pt(p0, c1, c2, p3, 0.34 if (idx % 2 == 0) else 0.66)
                    vr = QRectF(mid_pt.x() - vw / 2.0, mid_pt.y() - vh / 2.0, vw, vh)
                    break
            placed_badges.append(vr)
            p.setPen(QPen(QColor(c.red(), c.green(), c.blue(), int(175 * am)), 1.0))
            p.setBrush(QColor(18, 21, 30, int(242 * am)))
            p.drawRoundedRect(vr, 10, 10)
            p.setPen(QColor(c.red(), c.green(), c.blue(), int(255 * am)))
            p.drawText(vr, Qt.AlignCenter, vtxt)

        for bn, r in self.node_rects.items():
            emp = self.emp_map.get(bn) or {}
            bst = emp.get('status', 'idle')
            is_hov = (bn == self.hovered_bot)
            if bn == self.chief_name:
                nc, nbd = QColor('#F5DC9B'), QColor(243, 208, 120, 175 if not is_hov else 240)
                ng = QLinearGradient(r.topLeft(), r.bottomRight()); ng.setColorAt(0.0, QColor('#342A1A')); ng.setColorAt(1.0, QColor('#1D1915'))
            elif bst == 'working':
                nc, nbd = QColor('#3AA2FF'), QColor(58, 162, 255, 165 if not is_hov else 235)
                ng = QLinearGradient(r.topLeft(), r.bottomRight()); ng.setColorAt(0.0, QColor('#1A304A')); ng.setColorAt(1.0, QColor('#141B27'))
            elif bst == 'needs_you':
                nc, nbd = QColor('#F59E0B'), QColor(245, 158, 11, 175)
                ng = QLinearGradient(r.topLeft(), r.bottomRight()); ng.setColorAt(0.0, QColor('#322513')); ng.setColorAt(1.0, QColor('#1B1713'))
            elif bst == 'done_unread':
                nc, nbd = QColor('#34D399'), QColor(52, 211, 153, 155)
                ng = QLinearGradient(r.topLeft(), r.bottomRight()); ng.setColorAt(0.0, QColor('#173025')); ng.setColorAt(1.0, QColor('#131D19'))
            else:
                nc, nbd = QColor('#9FAAC0'), QColor(255, 255, 255, 52 if not is_hov else 128)
                ng = QLinearGradient(r.topLeft(), r.bottomRight()); ng.setColorAt(0.0, QColor('#212531')); ng.setColorAt(1.0, QColor('#171922'))

            npath = QPainterPath()
            npath.addRoundedRect(r, 9, 9)
            p.fillPath(npath, QBrush(ng))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(nbd, 1.1))
            p.drawPath(npath)

            av_x, av_y = r.left() + 5.0, r.top() + (r.height() - 24.0) / 2.0
            pm = self.pms.get(bn)
            if pm:
                p.setPen(QPen(QColor(nc.red(), nc.green(), nc.blue(), 135), 1.3))
                p.drawEllipse(QRectF(av_x - 1.0, av_y - 1.0, 26.0, 26.0))
                p.drawPixmap(int(av_x), int(av_y), pm)
            else:
                p.setPen(QPen(QColor(58, 162, 255, 185), 1.3))
                p.setBrush(QColor(58, 162, 255, 42))
                p.drawEllipse(QRectF(av_x, av_y, 24.0, 24.0))
                p.setFont(ui_font(12))
                p.setPen(QColor('#7CC7FF'))
                p.drawText(QRectF(av_x, av_y, 24.0, 24.0), Qt.AlignCenter, '⚡')

            p.setFont(ui_font(14))
            p.setPen(QColor('#F8FAFC'))
            tx, tw = r.left() + 34.0, r.width() - 44.0
            p.drawText(QRectF(tx, r.top(), tw, r.height()), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(bn, Qt.ElideRight, max(24, int(tw))))
            p.setPen(Qt.NoPen)
            p.setBrush(nc)
            p.drawEllipse(QPointF(r.right() - 7.0, r.center().y()), 2.6, 2.6)

        p.setPen(QPen(QColor(255, 255, 255, 14), 1.0))
        p.drawLine(QPointF(12, h - 22), QPointF(w - 12, h - 22))
        if active_ticker_edge:
            tsrc, tdst, tverb, treason, tcol, _ = active_ticker_edge
            tc = QColor(tcol or '#7CC7FF')
            p.setPen(Qt.NoPen); p.setBrush(tc)
            p.drawEllipse(QPointF(16, h - 11), 2.6, 2.6)
            p.setFont(ui_font(12))
            prefix = f'{tsrc} → {tdst} ({tverb}): '
            pw_pre = p.fontMetrics().horizontalAdvance(prefix)
            p.setPen(tc)
            p.drawText(QRectF(24, h - 20, pw_pre + 4, 18), Qt.AlignLeft | Qt.AlignVCenter, prefix)
            p.setPen(QColor('#B8C4D6'))
            rem_w = max(40, int(w - 36 - pw_pre))
            p.drawText(QRectF(24 + pw_pre + 2, h - 20, rem_w, 18), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(treason or st['flow_click_hint'], Qt.ElideRight, rem_w))
        p.end()


# ==================== LIVE PROGRESS CARD (6-CARD GRID) ====================
class ActiveProgressCard(QWidget):
    def __init__(self, emp, dept_short, avatars_dir, strings, overdue_threshold=3.0, card_h=102, phase_offset=0.0, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.st, self.phase_offset, self.on_click_bot = strings, phase_offset, on_click_bot
        self.hovered, self.t = False, 0.0
        self.setFixedHeight(card_h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.bot = emp.get('bot', 'Agent')
        self.dept = dept_short
        self.status = emp.get('status', 'idle')
        self.stuck = bool(emp.get('stuck'))
        self.overdue_mins = get_needs_overdue_mins(emp)
        self.is_overdue = (self.status == 'needs_you' and self.overdue_mins >= overdue_threshold)
        self.rel_time = emp.get('rel_time', '')
        self.summary = clean_summary(emp.get('summary') or '', limit=88, strings=strings)
        self.pm = get_circle_pixmap(self.bot, emp.get('avatar_path'), avatars_dir, 40, dimmed=False)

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
        w, h, st = self.width(), self.height(), self.st
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 10, 10)
        bg = QLinearGradient(0, 0, w * 0.45, h)
        if self.stuck or self.is_overdue:
            bg.setColorAt(0.0, QColor('#36171B' if not self.hovered else '#441C21')); bg.setColorAt(1.0, QColor('#1A1316'))
            bd, accent = QColor(239, 68, 68, 175), QColor('#EF4444')
            badge_txt = st['stuck'] if self.stuck else st['urgent'].format(m=int(self.overdue_mins))
        elif self.status == 'needs_you':
            bg.setColorAt(0.0, QColor('#332411' if not self.hovered else '#402D15')); bg.setColorAt(1.0, QColor('#1A1713'))
            bd, accent, badge_txt = QColor(245, 158, 11, 140), QColor('#F59E0B'), st['needs_you']
        elif self.status == 'working':
            bg.setColorAt(0.0, QColor('#172536' if not self.hovered else '#1D3046')); bg.setColorAt(1.0, QColor('#14161B'))
            bd, accent, badge_txt = QColor(58, 162, 255, 105 if not self.hovered else 165), QColor('#3AA2FF'), st['working']
        elif self.status == 'done_unread':
            bg.setColorAt(0.0, QColor('#162820' if not self.hovered else '#1C3328')); bg.setColorAt(1.0, QColor('#131917'))
            bd, accent, badge_txt = QColor(52, 211, 153, 95), QColor('#34D399'), st['completed']
        else:
            bg.setColorAt(0.0, QColor('#1B1B1F' if not self.hovered else '#23242A')); bg.setColorAt(1.0, QColor('#141418'))
            bd, accent, badge_txt = QColor(255, 255, 255, 20), QColor('#8F98A6'), st['recent']

        p.fillPath(path, QBrush(bg))
        p.setPen(QPen(bd, 1.0))
        p.drawPath(path)

        phase = self.t + self.phase_offset
        fy = math.sin(phase * 2.2) * 1.5 if self.status == 'working' else 0.0
        av_cx, av_cy, av_r = 30.0, 30.0 + fy, 20.0
        ring_rect = QRectF(av_cx - av_r - 2.6, av_cy - av_r - 2.6, (av_r + 2.6) * 2, (av_r + 2.6) * 2)
        p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 52), 1.8))
        p.drawEllipse(ring_rect)
        if self.status == 'working':
            p.setPen(QPen(accent, 2.4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(ring_rect, int(((-phase * 115.0) % 360.0) * 16), 110 * 16)
        elif self.status == 'needs_you' or self.stuck:
            p.setPen(QPen(accent, 2.0))
            p.drawEllipse(ring_rect)
        p.drawPixmap(int(av_cx - av_r), int(av_cy - av_r), self.pm)

        tx, tw = 58.0, w - 68.0
        p.setFont(ui_font(15))
        p.setPen(QColor('#F8FAFC'))
        el_n = p.fontMetrics().elidedText(self.bot, Qt.ElideRight, max(50, int(tw - 58)))
        p.drawText(QRectF(tx, 7, tw - 54, 21), Qt.AlignLeft | Qt.AlignVCenter, el_n)

        p.setFont(ui_font(11))
        p.setPen(QColor('#8A95A8'))
        p.drawText(QRectF(tx, 8, tw, 18), Qt.AlignRight | Qt.AlignVCenter, self.rel_time)

        # Row 2: Status pill + Dept pill
        p.setFont(ui_font(11))
        bw = p.fontMetrics().horizontalAdvance(badge_txt) + 18
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 36))
        p.drawRoundedRect(QRectF(tx, 30, bw, 18), 5, 5)
        dot_a = int(255 * (0.42 + 0.58 * (0.5 + 0.5 * math.sin(phase * 2.6)))) if (self.status == 'working' or self.is_overdue) else 255
        p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), dot_a))
        p.drawEllipse(QPointF(tx + 7.5, 39.0), 2.7, 2.7)
        p.setPen(accent)
        p.drawText(QRectF(tx + 13, 30, bw - 14, 18), Qt.AlignLeft | Qt.AlignVCenter, badge_txt)

        dx = tx + bw + 5
        dw = p.fontMetrics().horizontalAdvance(self.dept) + 10
        if dx + dw < w - 10:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 14))
            p.drawRoundedRect(QRectF(dx, 30, dw, 18), 5, 5)
            p.setPen(QColor('#A3AEBF'))
            p.drawText(QRectF(dx, 30, dw, 18), Qt.AlignCenter, self.dept)

        # Summary (2 or 3 crisp lines, zero slicing!)
        p.setFont(ui_font(13))
        p.setPen(QColor('#D6DEEA'))
        sum_y = 54
        max_l = 3 if h >= 122 else 2
        draw_elided_multiline(p, QRectF(12, sum_y, w - 24, h - sum_y - 6), self.summary, max_lines=max_l)

        if self.status == 'working':
            p.setClipPath(path)
            bar_y = h - 2.4
            p.fillRect(QRectF(0, bar_y, w, 2.4), QColor(58, 162, 255, 26))
            x0, seg_w = (((phase * 0.32) % 1.4) - 0.2) * w, w * 0.36
            grad = QLinearGradient(x0, 0, x0 + seg_w, 0)
            grad.setColorAt(0.0, QColor(58, 162, 255, 0))
            grad.setColorAt(0.5, QColor(88, 184, 255, 235))
            grad.setColorAt(1.0, QColor(58, 162, 255, 0))
            p.fillRect(QRectF(x0, bar_y, seg_w, 2.4), QBrush(grad))
        p.end()


# ==================== CLEAN DESK TILE FOR 2x3 EQUAL PANORAMA ROOMS ====================
class CleanDeskTile(QWidget):
    """High-contrast compact desk tile with clean Lead badge (ZERO yellow tint when resting!)."""
    def __init__(self, emp, avatars_dir, strings, overdue_threshold=3.0, is_lead=False, tile_h=38, phase_offset=0.0, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.st, self.on_click_bot, self.phase_offset, self.is_lead = strings, on_click_bot, phase_offset, is_lead
        self.hovered, self.t = False, 0.0
        self.setFixedHeight(tile_h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.bot = emp.get('bot', 'Agent')
        self.status = emp.get('status', 'idle')
        self.stuck = bool(emp.get('stuck'))
        self.overdue_mins = get_needs_overdue_mins(emp)
        self.is_overdue = (self.status == 'needs_you' and self.overdue_mins >= overdue_threshold)
        self.rel_time = emp.get('rel_time', '')
        self.is_active = self.status in ('needs_you', 'working', 'done_unread') or self.stuck
        self.av_size = 26 if tile_h >= 38 else 22
        self.pm = get_circle_pixmap(self.bot, emp.get('avatar_path'), avatars_dir, self.av_size, dimmed=(not self.is_active))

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
        w, h, st = self.width(), self.height(), self.st
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 7, 7)

        if self.stuck or self.is_overdue:
            dot_c, bg, bd, txt_c = QColor('#EF4444'), QBrush(QColor(239, 68, 68, 34)), QColor(239, 68, 68, 165), QColor('#FFF5F5')
            st_txt = st['urgent'].format(m=int(self.overdue_mins)) if self.is_overdue else st['stuck']
        elif self.status == 'needs_you':
            dot_c, bg, bd, txt_c = QColor('#F59E0B'), QBrush(QColor(245, 158, 11, 28)), QColor(245, 158, 11, 135), QColor('#FFFBF2')
            st_txt = f"{st['needs_you']} · {self.rel_time}"
        elif self.status == 'working':
            dot_c = QColor('#3AA2FF')
            g = QLinearGradient(0, 0, w, 0)
            g.setColorAt(0.0, QColor('#172A40' if not self.hovered else '#1E3652'))
            g.setColorAt(1.0, QColor('#151A22'))
            bg, bd, txt_c, st_txt = QBrush(g), QColor(58, 162, 255, 118), QColor('#F8FAFC'), f"{st['working']} · {self.rel_time}"
        elif self.status == 'done_unread':
            dot_c, bg, bd, txt_c = QColor('#34D399'), QBrush(QColor('#162820')), QColor(52, 211, 153, 95), QColor('#ECFDF5')
            st_txt = f"{st['completed']} · {self.rel_time}"
        else:
            # Neutral sleek obsidian at rest even for Lead (ZERO yellow tint when resting!)
            bg = QBrush(QColor('#17181E' if not self.hovered else '#21242D'))
            bd = QColor(255, 255, 255, 15 if not self.hovered else 38)
            txt_c = QColor('#DCE3EE') if self.is_lead else QColor('#BAC4D4')
            dot_c = QColor(255, 255, 255, 52)
            st_txt = f"{st['resting']} · {self.rel_time}"

        p.fillPath(path, bg)
        p.setPen(QPen(bd, 1.0))
        p.drawPath(path)

        av_y = (h - self.av_size) // 2
        if self.status == 'working':
            p.setPen(QPen(dot_c, 1.8))
            p.drawEllipse(QRectF(6.5, av_y - 1.5, self.av_size + 3, self.av_size + 3))
        elif self.is_overdue or self.status == 'needs_you':
            p.setPen(QPen(dot_c, 1.6))
            p.drawEllipse(QRectF(6.5, av_y - 1.5, self.av_size + 3, self.av_size + 3))
        p.drawPixmap(8, av_y, self.pm)

        tx = 8 + self.av_size + 8
        tw = w - tx - 14
        p.setFont(ui_font(13))
        p.setPen(txt_c)
        lead_txt = st['lead_tag'] if self.is_lead else ''
        badge_w = (p.fontMetrics().horizontalAdvance(lead_txt) + 12) if lead_txt else 0
        el_n = p.fontMetrics().elidedText(self.bot, Qt.ElideRight, max(24, int(tw - badge_w - 4)))
        nw = p.fontMetrics().horizontalAdvance(el_n)
        p.drawText(QRectF(tx, 2, tw - badge_w, 18), Qt.AlignLeft | Qt.AlignVCenter, el_n)

        if lead_txt:
            rx = tx + nw + 5
            p.setFont(ui_font(10))
            bw = p.fontMetrics().horizontalAdvance(lead_txt) + 8
            p.setPen(QPen(QColor(255, 255, 255, 42), 0.9))
            p.setBrush(QColor(255, 255, 255, 18))
            p.drawRoundedRect(QRectF(rx, 4, bw, 15), 4, 4)
            p.setPen(QColor('#CBD5E1'))
            p.drawText(QRectF(rx, 4, bw, 15), Qt.AlignCenter, lead_txt)

        p.setFont(ui_font(11))
        p.setPen(dot_c if self.is_active else QColor('#7C879B'))
        p.drawText(QRectF(tx, h - 17, tw, 15), Qt.AlignLeft | Qt.AlignVCenter, p.fontMetrics().elidedText(st_txt, Qt.ElideRight, max(20, int(tw))))

        al = int(255 * (0.42 + 0.58 * (0.5 + 0.5 * math.sin((self.t + self.phase_offset) * 2.5)))) if (self.status == 'working' or self.is_overdue) else dot_c.alpha()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(dot_c.red(), dot_c.green(), dot_c.blue(), al))
        p.drawEllipse(QPointF(w - 9, h / 2.0), 2.8 if self.is_active else 2.2, 2.8 if self.is_active else 2.2)
        p.end()


# ==================== 6TH CELL: ACTION INBOX ROW (待拍板 · 今日交差) ====================
class InboxRowWidget(QWidget):
    def __init__(self, emp, avatars_dir, strings, overdue_threshold=3.0, row_h=44, on_click_bot=None, parent=None):
        super().__init__(parent)
        self.st, self.on_click_bot = strings, on_click_bot
        self.hovered, self.t = False, 0.0
        self.setFixedHeight(row_h)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.bot = emp.get('bot', 'Agent')
        self.status = emp.get('status', 'idle')
        self.overdue_mins = get_needs_overdue_mins(emp)
        self.is_overdue = (self.status == 'needs_you' and self.overdue_mins >= overdue_threshold)
        self.rel_time = emp.get('rel_time', '')
        self.summary = clean_summary(emp.get('summary') or '', limit=64, strings=strings)
        self.pm = get_circle_pixmap(self.bot, emp.get('avatar_path'), avatars_dir, 26, dimmed=False)

    def set_time(self, t):
        if self.is_overdue:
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
        w, h, st = self.width(), self.height(), self.st
        path = QPainterPath()
        path.addRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 7, 7)

        if self.is_overdue:
            ac, bg, bd, tag = QColor('#EF4444'), QColor('#34161B' if not self.hovered else '#441C23'), QColor(239, 68, 68, 175), st['urgent'].format(m=int(self.overdue_mins))
        elif self.status == 'needs_you':
            ac, bg, bd, tag = QColor('#F59E0B'), QColor('#2E2212' if not self.hovered else '#3B2B16'), QColor(245, 158, 11, 145), st['needs_you']
        elif self.status == 'done_unread':
            ac, bg, bd, tag = QColor('#34D399'), QColor('#152820' if not self.hovered else '#1C352B'), QColor(52, 211, 153, 105), st['completed']
        else:
            ac, bg, bd, tag = QColor('#94A3B8'), QColor('#181A22' if not self.hovered else '#222633'), QColor(255, 255, 255, 18), st['inbox_today']

        p.fillPath(path, bg)
        p.setPen(QPen(bd, 1.0))
        p.drawPath(path)

        p.drawPixmap(7, (h - 26) // 2, self.pm)
        tx = 39
        p.setFont(ui_font(10))
        tw_tag = p.fontMetrics().horizontalAdvance(tag) + 10
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(ac.red(), ac.green(), ac.blue(), 42))
        p.drawRoundedRect(QRectF(tx, 5, tw_tag, 16), 4, 4)
        p.setPen(ac)
        p.drawText(QRectF(tx, 5, tw_tag, 16), Qt.AlignCenter, tag)

        nx = tx + tw_tag + 6
        p.setFont(ui_font(13))
        p.setPen(QColor('#F8FAFC'))
        el_n = p.fontMetrics().elidedText(self.bot, Qt.ElideRight, max(40, int(w - nx - 52)))
        p.drawText(QRectF(nx, 3, w - nx - 50, 19), Qt.AlignLeft | Qt.AlignVCenter, el_n)

        p.setFont(ui_font(11))
        p.setPen(QColor('#8A95A8'))
        p.drawText(QRectF(tx, 4, w - tx - 8, 17), Qt.AlignRight | Qt.AlignVCenter, self.rel_time)

        p.setFont(ui_font(12))
        p.setPen(QColor('#C8D2E2'))
        el_s = p.fontMetrics().elidedText(self.summary, Qt.ElideRight, max(40, int(w - tx - 10)))
        p.drawText(QRectF(tx, h - 19, w - tx - 10, 16), Qt.AlignLeft | Qt.AlignVCenter, el_s)
        p.end()


class BridgeSignals(QObject):
    orca_ready = Signal(dict)
    hw_ready = Signal(dict)
    weather_ready = Signal(str, str)
    toast_msg = Signal(str)


# ==================== MAIN STUDIO WINDOW ====================
class OrcaVerticalStudio(QWidget):
    def __init__(self, cfg, orient_override=None, pos_override=None, mon_override=None, demo_override=None, lang_override=None, preview_size=None, floating=False, memo_override=None):
        super().__init__()
        self.cfg = cfg
        self.floating = floating
        self.lang = (lang_override or cfg.get('lang') or 'zh').lower()
        if self.lang not in I18N:
            self.lang = 'zh'
        self.st = I18N[self.lang]

        mode_cfg = (cfg.get('mode') or 'auto').lower()
        self.demo_mode = demo_override if demo_override is not None else (mode_cfg == 'demo')
        self.auto_mode = (demo_override is None and mode_cfg == 'auto')
        self.orca_cfg = cfg.get('orca') or {}
        self.hw_cfg = cfg.get('hardware') or {}
        self.wx_cfg = cfg.get('weather') or {}
        self.memo_cfg = cfg.get('quick_memo') or {}

        # 5 custom groups (in demo/preview pick matching language defaults; in live optionally sync Orca sidebar folders)
        if self.demo_mode or preview_size:
            self.depts = DEFAULT_EN_DEPTS if self.lang == 'en' else DEFAULT_ZH_DEPTS
        else:
            orca_folders = load_orca_sidebar_folders() if self.orca_cfg.get('use_orca_sidebar_folders', True) else None
            self.depts = orca_folders or (cfg.get('departments') or (DEFAULT_EN_DEPTS if self.lang == 'en' else DEFAULT_ZH_DEPTS))
        self.depts = self.depts[:5]

        self.chief_name = ('Core Chief' if self.lang == 'en' else '总参谋·星核') if (self.demo_mode or preview_size) else (self.orca_cfg.get('chief_agent') or '总参谋·星核')
        self.overdue_threshold = float(self.orca_cfg.get('overdue_alert_minutes', 3))
        self.avatars_dir = self.orca_cfg.get('avatars_dir') or ''
        self.orca_cli = self.orca_cfg.get('orca_cli') or 'orca'

        self.setWindowTitle('OrcaVerticalStudio')
        self.setWindowFlags(Qt.FramelessWindowHint if floating else (Qt.FramelessWindowHint | Qt.Tool))
        self.setAttribute(Qt.WA_TranslucentBackground, True)

        self.mon = None
        if preview_size:
            self.win_w, self.win_h = preview_size
            self.orientation = 'portrait' if self.win_h > self.win_w else 'landscape'
            self.setFixedSize(self.win_w, self.win_h)
        else:
            disp_cfg = cfg.get('display') or {}
            self.mon = select_monitor(mon_override or disp_cfg.get('monitor', 'auto'), orient_override or disp_cfg.get('orientation', 'auto'))
            x, y, w, h, self.orientation = compute_geometry(self.mon, disp_cfg, orient_override, pos_override)
            self.win_w, self.win_h = w, h
            self.setFixedSize(w, h)
            self.move(x, y)

        self.signals = BridgeSignals()
        self.signals.orca_ready.connect(self._apply_orca)
        self.signals.hw_ready.connect(self._apply_hw)
        self.signals.weather_ready.connect(self._apply_weather)
        self.signals.toast_msg.connect(self._show_toast)

        self.dept_filter = 'ALL'
        self.orca_data = {}
        self.last_orca_sig = None
        self.animated_widgets = []
        self.anim_t = 0.0
        self.running = True
        self.is_preview = bool(preview_size)
        self.cpu_samples = collections.deque(maxlen=5)

        self._build_ui()

        # Optional companion QuickMemoWindow (portrait desktop mode)
        self.memo_win = None
        want_memo = memo_override if memo_override is not None else bool(self.memo_cfg.get('enabled', False))
        if want_memo and not self.is_preview and not self.floating and self.mon and self.orientation == 'portrait':
            memo_file = BASE_DIR / (self.memo_cfg.get('file') or 'quick_memo.json')
            self.memo_win = QuickMemoWindow(memo_file, self.st, self.mon)
            self.memo_win.show()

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
        focus_bot_in_orca(bot_name, self.orca_cli, self.demo_mode, self.st, on_status=lambda m: self.signals.toast_msg.emit(m))

    def _build_ui(self):
        # Strictly weight 500 in QSS to avoid Windows Qt font-weight:600 Thin blurry fallback!
        self.setStyleSheet("""
            QWidget { font-family: "Noto Sans SC", "Microsoft YaHei UI", "Segoe UI"; font-weight: 500; color: #F0F4FA; }
            QFrame#SegWrap { background: #121318; border: 1px solid rgba(255,255,255,0.08); border-radius: 8px; }
            QPushButton#ActionBtn {
                background: rgba(34,36,44,0.88); border: 1px solid rgba(255,255,255,0.12); border-radius: 7px;
                color: #D8DEE9; font-size: 13px; font-weight: 500; padding: 0 11px; min-height: 28px; max-height: 28px;
            }
            QPushButton#ActionBtn:hover { background: rgba(58,162,255,0.16); border-color: rgba(58,162,255,0.58); color: #7CC7FF; }
            QPushButton#PrimaryBtn {
                background: rgba(58,162,255,0.16); border: 1px solid rgba(58,162,255,0.72); border-radius: 7px;
                color: #7CC7FF; font-size: 13px; font-weight: 500; padding: 0 13px; min-height: 28px; max-height: 28px;
            }
            QPushButton#PrimaryBtn:hover { background: rgba(58,162,255,0.28); color: #FFFFFF; }
            QPushButton#SegBtn {
                background: transparent; border: none; border-radius: 6px; color: #96A1B2;
                font-size: 12px; font-weight: 500; padding: 0 7px; min-height: 26px; max-height: 26px;
            }
            QPushButton#SegBtn:hover { color: #F8FAFC; }
            QPushButton#SegBtnActive {
                background: rgba(58,162,255,0.18); border: 1px solid rgba(58,162,255,0.62); border-radius: 6px;
                color: #7CC7FF; font-size: 12px; font-weight: 500; padding: 0 7px; min-height: 26px; max-height: 26px;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(10)

        # ---- Top Bar: Clock + Date + Crisp Vector Weather Icon + 4 Semantic Hardware Rings ----
        b1 = ObsidianGlassCard(radius=12)
        b1.setFixedHeight(88)
        b1_lay = QHBoxLayout(b1)
        b1_lay.setContentsMargins(16, 9, 16, 9)
        b1_lay.setSpacing(12)

        hero_left = QHBoxLayout()
        hero_left.setSpacing(12)
        self.lbl_clock = QLabel('14:30')
        self.lbl_clock.setStyleSheet('font-family: "DIN Next LT Pro", "Cascadia Mono", Consolas; font-size: 36px; font-weight: 700; color: #F8FAFC;')
        hero_left.addWidget(self.lbl_clock)

        dw_col = QVBoxLayout(); dw_col.setSpacing(2)
        self.lbl_date = QLabel('--/--')
        self.lbl_date.setStyleSheet('font-size: 15px; font-weight: 500; color: #E2E8F0;')
        self.lbl_weather = QLabel(self.wx_cfg.get('city', ''))
        self.lbl_weather.setStyleSheet('font-size: 14px; font-weight: 500; color: #B8C4D6;')
        dw_col.addStretch(); dw_col.addWidget(self.lbl_date); dw_col.addWidget(self.lbl_weather); dw_col.addStretch()
        hero_left.addLayout(dw_col)

        self.wx_icon = WeatherIconWidget()
        hero_left.addWidget(self.wx_icon)
        b1_lay.addLayout(hero_left)

        vsep = QFrame(); vsep.setFixedWidth(1); vsep.setStyleSheet('background: rgba(255,255,255,0.09); margin: 6px 2px;')
        b1_lay.addWidget(vsep)

        self.ring_ram = SemanticRingGauge(self.st['ram_free'])
        self.ring_cpu = SemanticRingGauge(self.st['cpu_load'])
        self.ring_gpu = SemanticRingGauge(self.st['gpu_vram'])
        self.ring_disk = SemanticRingGauge(self.st['disk_free'])
        for rg in (self.ring_ram, self.ring_cpu, self.ring_gpu, self.ring_disk):
            b1_lay.addWidget(rg, 1)
        root.addWidget(b1)

        # ---- Main Flagship AI Employee Studio ----
        b2 = ObsidianGlassCard(radius=12)
        b2_lay = QVBoxLayout(b2)
        b2_lay.setContentsMargins(16, 12, 16, 12)
        b2_lay.setSpacing(9)

        h2 = QHBoxLayout(); h2.setSpacing(8)
        t2 = QLabel(self.st['studio_title'])
        t2.setStyleSheet('font-size: 20px; font-weight: 700; color: #F8FAFC;')
        h2.addWidget(t2)
        self.lbl_counts = QLabel(self.st['syncing'])
        self.lbl_counts.setStyleSheet('font-size: 13px; color: #9BA7BA; margin-left: 4px;')
        h2.addWidget(self.lbl_counts)
        self.lbl_toast = QLabel('')
        self.lbl_toast.setStyleSheet('font-size: 12px; color: #7CC7FF; margin-left: 6px;')
        h2.addWidget(self.lbl_toast)
        h2.addStretch()

        seg_wrap = QFrame(); seg_wrap.setObjectName('SegWrap')
        seg_lay = QHBoxLayout(seg_wrap); seg_lay.setContentsMargins(3, 3, 3, 3); seg_lay.setSpacing(2)
        self.dept_btns = {}
        for dkey, dlabel in [('ALL', self.st['all'])] + [(d['name'], d.get('short', d['name'])) for d in self.depts[:5]]:
            sb = QPushButton(dlabel)
            sb.setObjectName('SegBtnActive' if dkey == 'ALL' else 'SegBtn')
            sb.setCursor(QCursor(Qt.PointingHandCursor))
            sb.clicked.connect(lambda checked=False, dk=dkey: self._set_dept_filter(dk))
            seg_lay.addWidget(sb)
            self.dept_btns[dkey] = sb
        h2.addWidget(seg_wrap)

        btn_orca = QPushButton(self.st['open_orca'])
        btn_orca.setObjectName('PrimaryBtn')
        btn_orca.setCursor(QCursor(Qt.PointingHandCursor))
        btn_orca.clicked.connect(lambda: bring_orca_to_front())
        h2.addWidget(btn_orca)

        if self.floating:
            btn_cls = QPushButton('×'); btn_cls.setObjectName('ActionBtn'); btn_cls.setFixedWidth(30)
            btn_cls.setCursor(QCursor(Qt.PointingHandCursor)); btn_cls.clicked.connect(self.close)
            h2.addWidget(btn_cls)
        b2_lay.addLayout(h2)

        self.studio_body = QWidget(); self.studio_body.setStyleSheet('background: transparent;')
        self.body_lay = QVBoxLayout(self.studio_body)
        self.body_lay.setContentsMargins(0, 0, 0, 0)
        self.body_lay.setSpacing(9)
        b2_lay.addWidget(self.studio_body, 1)
        root.addWidget(b2, 1)

    def _show_toast(self, msg):
        self.lbl_toast.setText(msg)
        QTimer.singleShot(3500, lambda: self.lbl_toast.setText(''))

    def _apply_weather(self, txt, wname):
        self.lbl_weather.setText(txt)
        if wname:
            self.wx_icon.set_weather(wname)

    def _set_dept_filter(self, dk):
        self.dept_filter = dk
        for k, b in self.dept_btns.items():
            b.setObjectName('SegBtnActive' if k == dk else 'SegBtn')
            b.style().unpolish(b)
            b.style().polish(b)
        self.last_orca_sig = None
        if self.orca_data:
            self._apply_orca(self.orca_data)

    def _start_loops(self):
        self.anim_timer = QTimer(self); self.anim_timer.timeout.connect(self._on_anim_tick); self.anim_timer.start(42)
        self.clk_timer = QTimer(self); self.clk_timer.timeout.connect(self._update_clock); self.clk_timer.start(1000)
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
        lt = time.localtime()
        wk = self.st['weekdays'][lt.tm_wday]
        self.lbl_clock.setText(f'{lt.tm_hour:02d}:{lt.tm_min:02d}')
        self.lbl_date.setText(
            f'{lt.tm_mon:02d}月{lt.tm_mday:02d}日 {wk}' if self.lang == 'zh'
            else f"{wk} · {time.strftime('%b %d', lt)}"
        )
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
            if self.memo_win:
                self.memo_win.sync_guard()
        except Exception:
            pass

    def _weather_loop(self):
        lat, lon, city = self.wx_cfg.get('latitude'), self.wx_cfg.get('longitude'), self.wx_cfg.get('city', '')
        if lat is None or lon is None:
            return
        while self.running:
            try:
                url = f'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code&timezone=auto'
                with urllib.request.urlopen(url, timeout=5) as r:
                    cur = (json.loads(r.read().decode('utf-8')).get('current') or {})
                    t = cur.get('temperature_2m')
                    wc = cur.get('weather_code')
                    wname = wmo_code_to_name(wc, self.lang) if wc is not None else ''
                    if isinstance(t, (int, float)):
                        self.signals.weather_ready.emit(f'{city} · {t:.1f}°C {wname}'.strip(), wname)
            except Exception:
                pass
            time.sleep(1800)

    def _collect_hw_once(self):
        # 5-sample trimmed rolling average (drops single highest burst spike so CPU never jitters 100% <-> 12%)
        raw_cpu = psutil.cpu_percent(interval=0.8)
        self.cpu_samples.append(raw_cpu)
        if len(self.cpu_samples) >= 3:
            s = sorted(self.cpu_samples)
            cpu = sum(s[:-1]) / len(s[:-1])
        else:
            cpu = sum(self.cpu_samples) / len(self.cpu_samples)

        vm = psutil.virtual_memory()
        d1 = self.hw_cfg.get('primary_disk') or 'C:'
        d2 = self.hw_cfg.get('secondary_disk') or ''
        disk_main = d2 if (d2 and os.path.exists(d2 + '\\')) else d1
        dm, dc = psutil.disk_usage(disk_main + '\\'), psutil.disk_usage(d1 + '\\')
        gpu_ok, gpu_temp, gpu_util, vram_free, vram_ratio = False, 0, 0, 0.0, 0.0
        if self.hw_cfg.get('show_gpu', True):
            try:
                out = subprocess.check_output(
                    ['nvidia-smi', '--query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'],
                    timeout=2, creationflags=0x08000000,
                ).decode('utf-8', errors='ignore').strip()
                if out:
                    parts = [x.strip() for x in out.splitlines()[0].split(',')]
                    gpu_temp, gpu_util = int(float(parts[0])), int(float(parts[1]))
                    u_gb, t_gb = float(parts[2]) / 1024.0, max(0.1, float(parts[3]) / 1024.0)
                    vram_free, vram_ratio, gpu_ok = max(0.0, t_gb - u_gb), max(0.0, (t_gb - u_gb) / t_gb), True
            except Exception:
                pass
        return {
            'cpu': cpu, 'ram_free_gb': vm.available / (1024 ** 3), 'ram_tot_gb': vm.total / (1024 ** 3),
            'ram_free_ratio': vm.available / vm.total if vm.total else 0.0,
            'disk_label': disk_main, 'disk_free_gb': dm.free / (1024 ** 3), 'disk_free_ratio': dm.free / dm.total if dm.total else 0.0,
            'c_free_gb': dc.free / (1024 ** 3), 'd1': d1, 'gpu_ok': gpu_ok, 'gpu_temp': gpu_temp, 'gpu_util': gpu_util,
            'vram_free_gb': vram_free, 'vram_free_ratio': vram_ratio,
        }

    def _hw_loop(self):
        psutil.cpu_percent(interval=None)
        while self.running:
            try:
                self.signals.hw_ready.emit(self._collect_hw_once())
            except Exception:
                pass
            time.sleep(2.0)

    def _apply_hw(self, d, instant=False):
        self.ring_ram.set_data(d['ram_free_ratio'], f"{d['ram_free_gb']:.1f}G", self.st['of_total'].format(tot=int(round(d['ram_tot_gb']))), mode='free', instant=instant)
        self.ring_cpu.set_data(d['cpu'] / 100.0, f"{d['cpu']:.0f}%", self.st['util'], mode='load', instant=instant)
        if d['gpu_ok']:
            self.ring_gpu.set_data(d['vram_free_ratio'], f"{d['vram_free_gb']:.1f}G", f"{d['gpu_temp']}°C · {d['gpu_util']}%", mode='free', instant=instant)
        else:
            self.ring_gpu.set_data(1.0 - d['cpu'] / 100.0, 'N/A', self.st['no_gpu'], mode='free', instant=instant)
        sub_d = self.st['c_free'].format(d1=d['d1'], gb=int(round(d['c_free_gb']))) if d['disk_label'] != d['d1'] else self.st['sys_drive']
        self.ring_disk.title = f"{d['disk_label']} {self.st['disk_free']}"
        self.ring_disk.set_data(d['disk_free_ratio'], f"{d['disk_free_gb']:.0f}G", sub_d, mode='free', instant=instant)

    def _orca_loop(self):
        api_url = self.orca_cfg.get('status_api')
        while self.running:
            payload = None
            if self.demo_mode:
                payload = build_demo_payload(self.lang)
            else:
                if api_url:
                    try:
                        req = urllib.request.Request(api_url, headers={'Cache-Control': 'no-cache'})
                        with urllib.request.urlopen(req, timeout=3.5) as r:
                            payload = json.loads(r.read().decode('utf-8', errors='replace'))
                    except Exception:
                        pass
                if not payload:
                    payload = collect_orca_native(self.orca_cli, self.lang)
                if not payload and self.auto_mode:
                    self.demo_mode = True
                    payload = build_demo_payload(self.lang)
            if payload:
                self.signals.orca_ready.emit(payload)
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
        row = QHBoxLayout(); row.setSpacing(8)
        bar = QFrame(); bar.setFixedSize(3, 14); bar.setStyleSheet('background: #3AA2FF; border: none; border-radius: 1px;')
        t = QLabel(title); t.setStyleSheet('font-size: 14px; font-weight: 500; color: #F0F4F8;')
        row.addWidget(bar); row.addWidget(t)
        if sub_text:
            s = QLabel(sub_text); s.setStyleSheet('font-size: 12px; color: #838C9C;')
            row.addWidget(s)
        line = QFrame(); line.setFixedHeight(1); line.setStyleSheet('background: rgba(255,255,255,0.08); border: none;')
        row.addWidget(line, 1)
        return row

    def _make_equal_dept_room(self, dept_cfg, members, room_h, cols, phase_start):
        dept_name = dept_cfg['name']
        lead_name = dept_cfg.get('lead') or (members[0].get('bot') if members else '')
        room = QFrame(); room.setObjectName('DeptRoom'); room.setFixedHeight(room_h)
        room.setStyleSheet('QFrame#DeptRoom { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #181920, stop:1 #111217); border: 1px solid rgba(243,208,120,0.13); border-radius: 10px; }')
        rl = QVBoxLayout(room); rl.setContentsMargins(10, 8, 10, 8); rl.setSpacing(5)

        n_over = sum(1 for m in members if m.get('status') == 'needs_you' and get_needs_overdue_mins(m) >= self.overdue_threshold)
        n_needs = sum(1 for m in members if m.get('status') == 'needs_you') - n_over
        n_work = sum(1 for m in members if m.get('status') == 'working')
        n_done = sum(1 for m in members if m.get('status') == 'done_unread')
        n_rest = len(members) - n_over - n_needs - n_work - n_done

        hr = QHBoxLayout(); hr.setSpacing(6)
        dot_c = '#EF4444' if n_over else ('#F59E0B' if n_needs else ('#3AA2FF' if n_work else '#6E7685'))
        bar = QFrame(); bar.setFixedSize(3, 13); bar.setStyleSheet(f'background: {dot_c}; border: none; border-radius: 1px;')
        nm = QLabel(dept_name); nm.setStyleSheet('font-size: 14px; font-weight: 500; color: #F5F8FC; border: none; background: transparent;')
        sp = []
        if n_over:  sp.append(f'<span style="color:#EF4444;">{self.st["cnt_urgent"].format(n=n_over)}</span>')
        if n_needs: sp.append(f'<span style="color:#F59E0B;">{self.st["cnt_review"].format(n=n_needs)}</span>')
        if n_work:  sp.append(f'<span style="color:#3AA2FF;">{self.st["cnt_work"].format(n=n_work)}</span>')
        if n_done:  sp.append(f'<span style="color:#34D399;">{self.st["cnt_done"].format(n=n_done)}</span>')
        sp.append(f'<span style="color:#7C879B;">{self.st["cnt_rest"].format(n=n_rest)}</span>')
        st_lbl = QLabel(' · '.join(sp)); st_lbl.setStyleSheet('font-size: 11px; border: none; background: transparent;')
        hr.addWidget(bar); hr.addWidget(nm); hr.addStretch(); hr.addWidget(st_lbl)
        rl.addLayout(hr)

        # Put Lead first cleanly, followed by team sorted by priority
        ordered = []
        lead_emp = next((m for m in members if m.get('bot') == lead_name), None)
        if lead_emp:
            ordered.append((lead_emp, True))
        for m in members:
            if m.get('bot') != lead_name:
                ordered.append((m, False))

        inner_h = room_h - 46
        tile_h = 38 if inner_h >= 126 else 35
        rows_avail = max(2, min(4, inner_h // (tile_h + 5)))
        max_slots = cols * rows_avail

        grid = QGridLayout(); grid.setSpacing(5); grid.setContentsMargins(0, 0, 0, 0)
        shown = ordered[:max_slots]
        for idx, (m, is_ld) in enumerate(shown):
            tile = CleanDeskTile(m, self.avatars_dir, self.st, self.overdue_threshold, is_lead=is_ld, tile_h=tile_h, phase_offset=(phase_start + idx) * 0.6, on_click_bot=self._on_click_bot)
            grid.addWidget(tile, idx // cols, idx % cols)
            if tile.status == 'working' or tile.is_overdue or tile.stuck:
                self.animated_widgets.append(tile)
        rl.addLayout(grid)
        rl.addStretch()

        short = dept_cfg.get('short', dept_name)
        foot_txt = self.st['room_more'].format(shown=len(shown), tot=len(members), s=short) if len(members) > len(shown) else self.st['room_all'].format(tot=len(members))
        foot = QLabel(foot_txt); foot.setStyleSheet('font-size: 11px; color: #727C8E; border: none; background: transparent;')
        rl.addWidget(foot)
        return room

    def _make_action_inbox_cell(self, emps, room_h):
        """6th Equal Cell: Action Inbox strictly sorted by Urgent (>3m Red) > Review (Amber) > Done (Green) > Today."""
        box = QFrame(); box.setObjectName('InboxCell'); box.setFixedHeight(room_h)
        box.setStyleSheet('QFrame#InboxCell { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1B1A1F, stop:1 #111218); border: 1px solid rgba(243,208,120,0.22); border-radius: 10px; }')
        bl = QVBoxLayout(box); bl.setContentsMargins(10, 8, 10, 8); bl.setSpacing(5)

        def inbox_key(e):
            st = e.get('status', 'idle')
            if st == 'needs_you':
                p = 0 if get_needs_overdue_mins(e) >= self.overdue_threshold else 1
            elif st == 'done_unread':
                p = 2
            else:
                p = 3
            return (p, -(e.get('last_ts') or 0))

        # Exclude working-only items from inbox unless nothing else; prioritize needs_you, done_unread, recent idle deliveries
        cands = [e for e in emps if e.get('status') in ('needs_you', 'done_unread')]
        seen = {e.get('bot') for e in cands}
        for e in sorted(emps, key=lambda x: -(x.get('last_ts') or 0)):
            if e.get('bot') not in seen and e.get('status') == 'idle':
                cands.append(e)
                seen.add(e.get('bot'))
        cands.sort(key=inbox_key)

        n_over = sum(1 for e in emps if e.get('status') == 'needs_you' and get_needs_overdue_mins(e) >= self.overdue_threshold)
        n_needs = sum(1 for e in emps if e.get('status') == 'needs_you') - n_over
        n_done = sum(1 for e in emps if e.get('status') == 'done_unread')

        hr = QHBoxLayout(); hr.setSpacing(6)
        bar = QFrame(); bar.setFixedSize(3, 13); bar.setStyleSheet(f'background: {"#EF4444" if n_over else ("#F59E0B" if n_needs else "#34D399")}; border: none; border-radius: 1px;')
        nm = QLabel(self.st['inbox_title']); nm.setStyleSheet('font-size: 14px; font-weight: 500; color: #F8FAFC; border: none; background: transparent;')
        sp = []
        if n_over:  sp.append(f'<span style="color:#EF4444;">{self.st["cnt_urgent"].format(n=n_over)}</span>')
        if n_needs: sp.append(f'<span style="color:#F59E0B;">{self.st["cnt_review"].format(n=n_needs)}</span>')
        if n_done:  sp.append(f'<span style="color:#34D399;">{self.st["cnt_done"].format(n=n_done)}</span>')
        st_lbl = QLabel(' · '.join(sp)); st_lbl.setStyleSheet('font-size: 11px; border: none; background: transparent;')
        hr.addWidget(bar); hr.addWidget(nm); hr.addStretch(); hr.addWidget(st_lbl)
        bl.addLayout(hr)

        inner_h = room_h - 38
        row_h = 44 if inner_h >= 190 else 41
        max_rows = max(3, inner_h // (row_h + 5))

        if not cands:
            em = QLabel(self.st['inbox_empty']); em.setAlignment(Qt.AlignCenter)
            em.setStyleSheet('font-size: 12px; color: #7C879B; border: none; background: transparent;')
            bl.addStretch(); bl.addWidget(em); bl.addStretch()
        else:
            for e in cands[:max_rows]:
                rw = InboxRowWidget(e, self.avatars_dir, self.st, self.overdue_threshold, row_h=row_h, on_click_bot=self._on_click_bot)
                bl.addWidget(rw)
                if rw.is_overdue:
                    self.animated_widgets.append(rw)
            bl.addStretch()
        return box

    def _apply_orca(self, od):
        self.orca_data = od
        if od.get('weather_temp') is not None:
            wname = od.get('weather_name', '')
            self._apply_weather(f"{od.get('weather_city', '')} · {od['weather_temp']:.1f}°C {wname}".strip(), wname)

        emps = list(od.get('employees') or [])
        chief_name = od.get('chief_agent') or self.chief_name
        self.chief_name = chief_name
        emp_map = {e.get('bot'): e for e in emps if e.get('bot')}

        chief_emp = emp_map.get(chief_name) or (emps[0] if emps else {'bot': chief_name, 'status': 'idle'})
        team_emps = [e for e in emps if e.get('bot') != chief_emp.get('bot')]

        n_over = sum(1 for e in emps if e.get('status') == 'needs_you' and get_needs_overdue_mins(e) >= self.overdue_threshold)
        n_needs = sum(1 for e in emps if e.get('status') == 'needs_you') - n_over
        n_work = sum(1 for e in emps if e.get('status') == 'working')
        n_done = sum(1 for e in emps if e.get('status') == 'done_unread')
        n_rest = len(emps) - n_over - n_needs - n_work - n_done

        parts = []
        if n_over:  parts.append(f'<span style="color:#EF4444;">{self.st["cnt_urgent"].format(n=n_over)}</span>')
        if n_needs: parts.append(f'<span style="color:#F59E0B;">{self.st["cnt_review"].format(n=n_needs)}</span>')
        parts.append(f'<span style="color:#3AA2FF;">{self.st["cnt_work"].format(n=n_work)}</span>')
        if n_done:  parts.append(f'<span style="color:#34D399;">{self.st["cnt_done"].format(n=n_done)}</span>')
        parts.append(f'<span style="color:#838C9C;">{self.st["cnt_rest"].format(n=n_rest)}</span>')
        self.lbl_counts.setText(' · '.join(parts))

        flows = od.get('live_flows') or []
        sig = (
            self.dept_filter,
            tuple((e.get('bot'), e.get('status'), get_needs_overdue_mins(e) >= self.overdue_threshold, e.get('rel_time'), (e.get('summary') or '')[:50]) for e in emps),
            tuple((f[0], f[1], f[2]) for f in flows),
        )
        if sig == self.last_orca_sig:
            return
        self.last_orca_sig = sig

        self.animated_widgets = []
        self._clear_layout(self.body_lay)

        def sort_key(x):
            st = x.get('status', 'idle')
            if st == 'needs_you':
                pr = 0 if get_needs_overdue_mins(x) >= self.overdue_threshold else 1
            elif st == 'working':
                pr = 2
            elif st == 'done_unread':
                pr = 3
            else:
                pr = 4
            return (pr, -(x.get('last_ts') or 0))

        by_dept = {d['name']: [] for d in self.depts}
        for e in team_emps:
            by_dept.setdefault(self._dept_for_bot(e.get('bot', '')), []).append(e)
        for dn in by_dept:
            by_dept[dn].sort(key=sort_key)

        pool = (by_dept.get(self.dept_filter) if self.dept_filter != 'ALL' else team_emps) or []
        active_sorted = sorted([e for e in pool if e.get('status') in ('needs_you', 'working', 'done_unread') or e.get('stuck')], key=sort_key)
        cards6 = active_sorted[:6]
        if len(cards6) < 6:
            seen_b = {c.get('bot') for c in cards6}
            cards6.extend([e for e in sorted(pool, key=lambda x: -(x.get('last_ts') or 0)) if e.get('bot') not in seen_b][:6 - len(cards6)])

        kpis = {
            'working': n_work, 'overdue': n_over, 'needs': n_needs,
            'done_unread': n_done, 'active': n_work + n_over + n_needs + n_done, 'total': len(emps),
        }
        m_thr = int(self.overdue_threshold)

        # ---- HERO ROW: L0 Chief Cockpit (38%) + Live Collab Flow Graph (62%) ----
        hero_h = 166 if self.orientation == 'landscape' else 180
        hero_row = QHBoxLayout(); hero_row.setSpacing(10)
        l0_card = L0CommanderBanner(chief_emp, kpis, self.avatars_dir, self.st, self.overdue_threshold, height=hero_h, on_click_bot=self._on_click_bot)
        flow_card = CollabFlowGraphCard(flows, emp_map, chief_emp.get('bot'), self.avatars_dir, self.st, height=hero_h, on_click_bot=self._on_click_bot)
        hero_row.addWidget(l0_card, 38)
        hero_row.addWidget(flow_card, 62)
        self.animated_widgets.extend([l0_card, flow_card])
        self.body_lay.addLayout(hero_row)

        if self.orientation == 'landscape':
            # Landscape Main Split: Left (36%) 6 Live Progress Cards (2x3) | Right (64%) Strict 2x3 Equal Grid (5 Groups + 6th Action Inbox)
            split = QHBoxLayout(); split.setSpacing(12)
            avail_h = max(460, self.win_h - 348)

            left_col = QVBoxLayout(); left_col.setSpacing(7)
            left_col.addLayout(self._make_section_label(self.st['sec_progress_land'], self.st['sec_progress_land_sub'].format(m=m_thr)))
            ag = QGridLayout(); ag.setSpacing(7); ag.setContentsMargins(0, 0, 0, 0)
            card_h = max(118, (avail_h - 41) // 3)
            for idx, m in enumerate(cards6[:6]):
                c = ActiveProgressCard(m, self._short_for_dept(self._dept_for_bot(m.get('bot', ''))), self.avatars_dir, self.st, self.overdue_threshold, card_h=card_h, phase_offset=idx * 0.75, on_click_bot=self._on_click_bot)
                ag.addWidget(c, idx // 2, idx % 2)
                self.animated_widgets.append(c)
            left_col.addLayout(ag)
            left_col.addStretch()

            right_col = QVBoxLayout(); right_col.setSpacing(7)
            right_col.addLayout(self._make_section_label(self.st['sec_grid_land'], self.st['sec_grid_land_sub']))
            g23 = QGridLayout(); g23.setSpacing(8); g23.setContentsMargins(0, 0, 0, 0)
            room_h = max(206, (avail_h - 35) // 2)
            for idx in range(5):
                if idx < len(self.depts):
                    dcfg = self.depts[idx]
                    rm = self._make_equal_dept_room(dcfg, by_dept.get(dcfg['name'], []), room_h=room_h, cols=1, phase_start=idx * 10)
                    g23.addWidget(rm, idx // 3, idx % 3)
            inbox = self._make_action_inbox_cell(emps, room_h=room_h)
            g23.addWidget(inbox, 1, 2)
            for col_i in range(3):
                g23.setColumnStretch(col_i, 1)
            right_col.addLayout(g23)
            right_col.addStretch()

            split.addLayout(left_col, 36)
            split.addLayout(right_col, 64)
            self.body_lay.addLayout(split, 1)
        else:
            # Portrait Stack: Middle 6 Live Progress Cards (3x2) -> Bottom Strict 2x3 Equal Grid (5 Groups + 6th Action Inbox)
            avail_h = max(920, self.win_h - 356)
            card_h = max(100, min(116, int(avail_h * 0.27) // 2))
            self.body_lay.addLayout(self._make_section_label(self.st['sec_progress'], self.st['sec_progress_sub'].format(m=m_thr)))
            ag = QGridLayout(); ag.setSpacing(8); ag.setContentsMargins(0, 0, 0, 0)
            for idx, m in enumerate(cards6[:6]):
                c = ActiveProgressCard(m, self._short_for_dept(self._dept_for_bot(m.get('bot', ''))), self.avatars_dir, self.st, self.overdue_threshold, card_h=card_h, phase_offset=idx * 0.8, on_click_bot=self._on_click_bot)
                ag.addWidget(c, idx // 3, idx % 3)
                self.animated_widgets.append(c)
            for col_i in range(3):
                ag.setColumnStretch(col_i, 1)
            self.body_lay.addLayout(ag)

            self.body_lay.addLayout(self._make_section_label(self.st['sec_grid'], self.st['sec_grid_sub']))
            g23 = QGridLayout(); g23.setSpacing(8); g23.setContentsMargins(0, 0, 0, 0)
            rem_h = max(600, avail_h - (card_h * 2 + 64))
            room_h = max(204, min(252, (rem_h - 16) // 3))
            for idx in range(5):
                if idx < len(self.depts):
                    dcfg = self.depts[idx]
                    rm = self._make_equal_dept_room(dcfg, by_dept.get(dcfg['name'], []), room_h=room_h, cols=2, phase_start=idx * 10)
                    g23.addWidget(rm, idx // 2, idx % 2)
            inbox = self._make_action_inbox_cell(emps, room_h=room_h)
            g23.addWidget(inbox, 2, 1)
            g23.setColumnStretch(0, 1)
            g23.setColumnStretch(1, 1)
            self.body_lay.addLayout(g23)
            self.body_lay.addStretch()

    def render_clean_preview(self, out_path):
        """Render clean offscreen demo PNG with ZERO desktop leak and ZERO EXIF/tEXt/iTXt metadata chunks."""
        self.lbl_clock.setText('21:30')
        self.lbl_date.setText('12月30日 周三' if self.lang == 'zh' else 'Wed · Dec 30')
        self._apply_hw({
            'cpu': 16.0, 'ram_free_gb': 11.4, 'ram_tot_gb': 32.0, 'ram_free_ratio': 0.356,
            'disk_label': 'D:', 'disk_free_gb': 412.0, 'disk_free_ratio': 0.44,
            'c_free_gb': 128.0, 'd1': 'C:', 'gpu_ok': True, 'gpu_temp': 41, 'gpu_util': 8,
            'vram_free_gb': 5.8, 'vram_free_ratio': 0.725,
        }, instant=True)
        self._apply_orca(build_demo_payload(self.lang))
        self.anim_t = 1.25
        for w in self.animated_widgets:
            w.set_time(self.anim_t)
        self.layout().activate()
        self.adjustSize()

        bg_pm = QPixmap(self.win_w + 44, self.win_h + 44)
        p = QPainter(bg_pm)
        g = QLinearGradient(0, 0, 0, bg_pm.height())
        g.setColorAt(0.0, QColor('#271E10'))
        g.setColorAt(0.32, QColor('#121110'))
        g.setColorAt(1.0, QColor('#0B0C0F'))
        p.fillRect(0, 0, bg_pm.width(), bg_pm.height(), QBrush(g))
        p.drawPixmap(22, 22, self.grab())
        p.end()

        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        tmp_png = str(out_path) + '.raw.png'
        bg_pm.save(tmp_png, 'PNG')
        # Re-save via Pillow with zero metadata (strips any tEXt / iTXt / zTXt / eXIf chunks!)
        with Image.open(tmp_png) as im:
            clean = Image.new('RGB', im.size)
            clean.paste(im.convert('RGB'))
            clean.save(out_path, format='PNG', optimize=True)
        try:
            os.remove(tmp_png)
        except Exception:
            pass
        print(f'Rendered [{self.lang}] clean 0-meta preview: {out_path} ({bg_pm.width()}x{bg_pm.height()})')

    def closeEvent(self, event):
        self.running = False
        if self.memo_win:
            try:
                self.memo_win.close()
            except Exception:
                pass
        try:
            if PID_FILE.exists():
                PID_FILE.unlink()
        except Exception:
            pass
        event.accept()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Orca Vertical Studio v2.0.0 — Desktop-Pinned Adaptive Multi-Agent Studio')
    parser.add_argument('--config', default=None)
    parser.add_argument('--demo', action='store_true', help='Launch in zero-dependency Demo Mode')
    parser.add_argument('--lang', choices=['zh', 'en'], default=None, help='UI & Demo language (zh | en)')
    parser.add_argument('--orientation', choices=['auto', 'portrait', 'landscape'], default=None)
    parser.add_argument('--position', choices=['auto', 'bottom', 'right', 'left', 'full'], default=None)
    parser.add_argument('--monitor', default=None, help='auto | portrait | landscape | primary | <index>')
    parser.add_argument('--memo', action='store_true', help='Enable companion Quick Memo desktop checklist (Portrait)')
    parser.add_argument('--floating', action='store_true', help='Interactive foreground preview window (Esc to close)')
    parser.add_argument('--render-preview', default=None, help='Render clean 0-metadata offscreen demo preview PNG and exit')
    args = parser.parse_args()

    cfg = load_config(args.config)
    app = QApplication(sys.argv)

    if args.render_preview:
        sz = (1580, 900) if args.orientation == 'landscape' else (1036, 1520)
        win = OrcaVerticalStudio(cfg, orient_override=args.orientation, demo_override=True, lang_override=args.lang, preview_size=sz)
        win.render_clean_preview(args.render_preview)
        sys.exit(0)

    ensure_single_instance()
    win = OrcaVerticalStudio(
        cfg, orient_override=args.orientation, pos_override=args.position, mon_override=args.monitor,
        demo_override=True if args.demo else None, lang_override=args.lang, floating=args.floating,
        memo_override=True if args.memo else None,
    )
    win.show()
    if args.floating:
        win.raise_()
        win.activateWindow()
    sys.exit(app.exec())
