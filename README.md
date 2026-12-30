<div align="center">

# 桌面 AI 员工工位台 · Orca Vertical Studio v2.0

**固定在 Windows 10/11 桌面上的横 / 竖屏多智能体实时工位 & 硬件中控台**

原生桌面硬钉（按 `Win + D` 不消失）· L0 总参谋黑金座舱 · 实时协作流转图 · 2×3 六等分全景与待拍板收件箱 · AI 一句话一键安装

[![GitHub Stars](https://img.shields.io/github/stars/XinHammer/orca-vertical-studio?style=for-the-badge&logo=github&color=3AA2FF&label=Star%20%E6%94%AF%E6%8C%81)](https://github.com/XinHammer/orca-vertical-studio/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](./LICENSE)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/XinHammer/orca-vertical-studio)
[![Website](https://img.shields.io/badge/XinHammer-xinhammer.cn-E8C97E?style=for-the-badge)](https://xinhammer.cn)

[简体中文](./README.md) · [English](./README_EN.md) · [AI 一键安装说明](./AI_SETUP.md)

> **由 大锤 / 新大锤创新（[XinHammer](https://xinhammer.cn)）开源出品。如果这个桌面工位台帮你把副屏 / 主屏变得更顺眼高效，欢迎顺手点一下右上角的 ⭐ Star 支持一下！**

</div>

---

## v2.0 核心改版亮点

- **L0 总参谋曜石黑金座舱**：顶置独立 L0 总控位，带双轨道流金光环、实时状态徽标、磨砂简报区与 4 项实时 KPI（工作中 / 待拍板 / 刚完工 / 今日活跃），一键直达总参谋对话。
- **实时协作流转图（Live Collab Flow Graph）**：纯只读直连本地 Orca `orchestration.db`，仅展示正在进行的跨员工派活、派工与询问流转（发光贝塞尔连线 + 流光能量包 + 悬停聚焦底部实时字幕），任务一结束自动清除、空闲时切换为柔和雷达待命态（0 历史假连线）。
- **严格 2×3 六等分全景网格 + 右下「待拍板 · 今日交差」收件箱**：
  - 5 个等宽等高自定义分组工位（支持自动只读同步本地 Orca 侧边栏分组，或通过 `config.json` 自由定制），精简中性「主力」标签（休息态零刺眼黄底）；
  - 第 6 格专属高优收件箱，严格按 **催拍板（>3 分钟标红）> 待拍板（琥珀）> 刚完工（翡翠绿）> 今日交差** 自动排序，点击任意条目直达对应 Orca 对话。
- **视觉与硬件细节全面精修**：
  - 全屏统一 `Noto Sans SC Medium` + `DIN Next LT Pro` 清晰字体栈，彻底规避 Windows Qt `font-weight: 600` 细体发糊问题；
  - 顶部新增 56×56 矢量天气大图标（Open-Meteo 实时天气码自动映射晴/多云/阴/雨/雷/雪/雾）；
  - CPU 负载圆环升级为 **5 点滑动去尖峰均值**，彻底消除瞬时脉冲抖动；
  - 内置可选桌面 **「随手清单」**（`--memo` 或配置开启），支持 2 秒外部写入热刷新与 `.tmp` 原子保存，方便外部 AI 助手直接把重点提醒推到桌面。

---

## 让你的 AI 助手「复制一句话一键安装」

直接把下面这段话发给你的 **Orca / Claude Code / Codex / Cursor / Antigravity**，AI 会自动识别你的显示器（横屏或竖屏）、装好独立环境、生成配置并**固定到你的桌面**：

```text
帮我克隆并安装 https://github.com/XinHammer/orca-vertical-studio ：按仓库里的 AI_SETUP.md 运行 install.ps1，自动检测我的显示器（横屏或竖屏）、安装依赖、生成配置，并以「桌面固定模式」启动中文界面。如果我电脑装了 Orca 就自动接真实员工状态，没装就先开中文演示模式。
```

---

## 效果预览（100% 纯虚构演示数据）

### 竖屏模式（固定在桌面图标区下方 · L0 座舱 + 实时流转图 + 6 联卡 + 2×3 六等分全景）
<p align="center">
  <img src="./assets/preview_portrait_zh.png" alt="竖屏中文预览" width="520" />
</p>

### 横屏模式（固定在桌面右侧 · 宽屏左右黄金双栏排布）
<p align="center">
  <img src="./assets/preview_landscape_zh.png" alt="横屏中文预览" width="840" />
</p>

---

## 完整特性一览

- **原生固定在桌面（Desktop-Pinned，像壁纸组件一样稳）**：默认通过 Win32 `GWLP_HWNDPARENT` 绑定到 Windows 桌面层并带 1 秒自愈守护——不占任务栏、不进 `Alt+Tab`、按 `Win+D` 或点桌面空白绝不消失，而打开任何正常应用窗口都会自然覆盖在上方；锁定 1:1 物理像素渲染，完美兼容多屏混合 DPI（如主屏 125% + 副屏 100%）。
- **横屏 & 竖屏自适应 + 自由选位停靠**：竖屏支持 `--position bottom | full`；横屏自动切换左右双栏布局，支持 `--position right | left | bottom | full` 及 `--monitor 0/1/2` 指定任意屏幕，全屏零滚动条。
- **开箱即用 · 零中转直连 Orca + 中英文演示模式**：检测到本机 `orca` CLI 自动读取实时工位与协作流转（纯本地只读，零额外服务、零云端上传）；未安装 Orca 自动切入内置全中文 / 英文零依赖演示模式。
- **纯本地、零隐私、全可配置**：所有团队分组、L0 总参谋名称、天气城市、硬件监控盘符与随手清单均由本地 `config.json` 控制，不含任何私域网络或第三方账号依赖。

---

## 手动一键安装（PowerShell）

```powershell
git clone https://github.com/XinHammer/orca-vertical-studio.git
cd orca-vertical-studio

# 自动识别横/竖屏，装好 .venv 依赖并以「桌面固定模式」启动中文界面
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1

# 横屏靠右固定 + 写入开机自启：
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Orientation landscape -Position right -Lang zh -Startup

# 竖屏固定 + 自动生成并应用单屏黑金渐变壁纸 + 开机自启：
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1 -Orientation portrait -Position bottom -Lang zh -ApplyWallpaper -Startup
```

### 常用命令行参数

```bash
# 中文桌面固定演示（默认）
python orca_vertical_studio.pyw --demo --lang zh

# 英文演示
python orca_vertical_studio.pyw --demo --lang en

# 横屏靠右 / 靠左 / 底部 / 全屏
python orca_vertical_studio.pyw --demo --orientation landscape --position right
python orca_vertical_studio.pyw --demo --orientation landscape --position left
python orca_vertical_studio.pyw --demo --orientation landscape --position bottom
python orca_vertical_studio.pyw --demo --orientation landscape --position full

# 竖屏同时开启右上「随手清单」（支持外部 JSON 写入热刷新）
python orca_vertical_studio.pyw --orientation portrait --memo

# 临时前台浮窗预览模式（按 Esc 关闭，不钉在桌面底层）
python orca_vertical_studio.pyw --demo --orientation landscape --floating
```

---

## 支持一下作者 ⭐

如果你喜欢这个项目，欢迎：

- 点一下右上角的 **⭐ Star** 收藏支持！
- 访问官网 [xinhammer.cn](https://xinhammer.cn) 了解更多新大锤创新开源作品与工具；
- 欢迎提 [Issue](https://github.com/XinHammer/orca-vertical-studio/issues) 分享你的横/竖屏桌面搭配或想要的新功能！

---

## 开源协议与隐私说明

[MIT License](./LICENSE) · Copyright (c) 2026 XinHammer

- **依赖说明**：`PySide6`（LGPL-3.0）由用户通过 `pip` 在运行时动态安装；本仓库仅包含 MIT 源码，不随仓打包任何第三方二进制。
- **网络说明**：除可选天气功能向 [Open-Meteo](https://open-meteo.com/) 请求配置经纬度天气外无任何外联（在 `config.json` 中将 `weather.enabled` 设为 `false` 即可 100% 离线运行）。
