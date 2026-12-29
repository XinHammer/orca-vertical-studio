<div align="center">

# 桌面 AI 员工工位台 · Orca Vertical Studio

**固定在 Windows 10/11 桌面上的横 / 竖屏 AI 员工实时工位 & 硬件中控台**

原生桌面硬钉（按 `Win + D` 不消失）· 横竖屏自适应 · 绿/黄/红硬件余量环 · AI 员工实时协作组织树 · AI 一句话一键安装

[![GitHub Stars](https://img.shields.io/github/stars/XinHammer/orca-vertical-studio?style=for-the-badge&logo=github&color=3AA2FF&label=Star%20%E6%94%AF%E6%8C%81)](https://github.com/XinHammer/orca-vertical-studio/stargazers)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C55E?style=for-the-badge)](./LICENSE)
[![Platform](https://img.shields.io/badge/Windows-10%20%2F%2011-0078D6?style=for-the-badge&logo=windows)](https://github.com/XinHammer/orca-vertical-studio)

[简体中文](./README.md) · [English](./README_EN.md) · [AI 一键安装说明](./AI_SETUP.md)

> **如果这个桌面工位台帮你把副屏 / 主屏变得更顺眼高效，欢迎顺手点一下右上角的 ⭐ Star 支持一下！你的每一颗 Star 都是持续更新的最大动力！**

</div>

---

## 让你的 AI 助手「复制一句话一键安装」

直接把下面这段话发给你的 **Orca / Claude Code / Codex / Cursor / Antigravity**，AI 会自动识别你的显示器（横屏或竖屏）、装好独立环境、生成配置并**固定到你的桌面**：

```text
帮我克隆并安装 https://github.com/XinHammer/orca-vertical-studio ：按仓库里的 AI_SETUP.md 运行 install.ps1，自动检测我的显示器（横屏或竖屏）、安装依赖、生成配置，并以「桌面固定模式」启动中文界面。如果我电脑装了 Orca 就自动接真实员工状态，没装就先开中文演示模式。
```

---

## 效果预览（纯虚构演示数据）

### 竖屏模式（固定在桌面图标区下方 · 50/50 黄金视线排布）
<p align="center">
  <img src="./assets/preview_portrait_zh.png" alt="竖屏中文预览" width="520" />
</p>

### 横屏模式（固定在桌面右侧 · 宽屏左右双栏排布）
<p align="center">
  <img src="./assets/preview_landscape_zh.png" alt="横屏中文预览" width="840" />
</p>

---

## 核心特性

- **原生固定在桌面（Desktop-Pinned，像壁纸组件一样稳）**
  - 默认通过 Win32 `GWLP_HWNDPARENT` 绑定到 Windows 桌面层并带 1 秒自愈守护：**不占任务栏、不进 `Alt+Tab`、按 `Win+D` 或点桌面空白绝不消失**，而打开任何正常软件窗口时都会自然覆盖在上方，零打扰；
  - 锁定 1:1 物理像素渲染，彻底解决多屏混合 DPI（如主屏 125% + 副屏 100%）导致的裁切或模糊。
- **横屏 & 竖屏自适应 + 自由选位停靠**
  - **竖屏**：支持 `--position bottom`（预留顶部图标区）或 `full`（全屏）；
  - **横屏**：自动切换左右双栏宽屏布局，支持 `--position right | left | bottom | full`，以及 `--monitor 0/1/2` 指定任意显示器；
  - **全屏零滚动条**：核心进展、协作连线与四部门领队组织树一眼看全。
- **开箱即用 · 内置 Orca 直连 + 中文/英文零依赖演示模式**
  - **零中转接入 Orca**：检测到本机安装 `orca` CLI 时自动直接采集全员实时状态（`orca worktree ps`），无需额外起任何中间服务，点击任意卡片或头像直接跳进 Orca 对应当前对话；
  - **没装 Orca 也能立刻体验**：自动切入全中文（或 `--lang en` 英文）演示模式，零依赖秒开。
- **绿 / 黄 / 红全语义色 + 员工协作关系可视化**
  - **硬件余量圆环**：内存剩余、CPU 负载、NVIDIA 显存温度（无 N 卡自动优雅降级）、磁盘余量按健康度自动区分绿 / 黄 / 红；
  - **AI 员工状态**：工作中 = 冰晶蓝（微浮头像 + 旋转光弧 + 底边流光进度条）；等你拍板 ≤3 分钟 = 琥珀黄、**超 3 分钟自动变红催拍板**；刚完工 = 翡翠绿；休息中 = 安静降对比；
  - **组织树 & 实时协作**：自动提取协作箭头条（`像素设计 ──▶ 文档大师`），下方 2×2 四部门均带「总管 / 领队」层级 + 组织连线 + 两行大工位。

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

# 临时前台浮窗预览模式（按 Esc 关闭，不钉在桌面底层）
python orca_vertical_studio.pyw --demo --orientation landscape --floating
```

---

## 支持一下作者 ⭐

如果你喜欢这个项目，或者想第一时间收到后续更新（单文件 `.exe` 打包、更多桌面主题与插件等）：

- 点一下页面右上角的 **⭐ Star** 收藏支持！
- 欢迎提 [Issue](https://github.com/XinHammer/orca-vertical-studio/issues) 分享你的横/竖屏桌面搭配或想要的新功能！

---

## 开源协议

[MIT License](./LICENSE) © 2026 XinHammer
