# Orca Vertical Studio（竖屏 / 横屏 AI 员工桌面中控台）

**轻量、纯本地、零滚动条的 Windows 10/11 桌面中控与 AI 员工实时工位套件**——原生支持**竖屏与横屏自适应布局**及多种停靠位置（底部 / 右侧 / 左侧 / 全屏），集单屏独立黑金渐变壁纸、桌面图标自动分区归位、绿/黄/红语义硬件圆环、以及动态多智能体工位厅于一体。

[English](./README.md) · [简体中文](./README_CN.md)

---

## 效果预览（纯虚构演示数据）

### 竖屏模式（例如 1080×1920 副屏）
<p align="center">
  <img src="./assets/preview_portrait.png" alt="竖屏模式预览" width="520" />
</p>

### 横屏模式（例如 1920×1080 / 2560×1440 主屏或副屏）
<p align="center">
  <img src="./assets/preview_landscape.png" alt="横屏模式预览" width="840" />
</p>

---

## 核心特性

- **横屏 & 竖屏自适应 + 自由选位停靠**
  - 竖屏模式采用上下 50/50 黄金视线排布（支持 `bottom` 预留顶部图标区或 `full` 全屏）；
  - 横屏模式自动切换为左右双栏宽屏排布（支持 `right` 靠右预留左侧图标栏、`left` 靠左、`bottom` 底部、`full` 全屏）；
  - **全屏零滚动条**：核心进展、协作连线与四部门组织树一眼看全。
- **Win32 桌面层级硬钉 + 混合 DPI 1:1 锐利渲染**
  - 绑定 Windows 桌面宿主层级（`GWLP_HWNDPARENT` + 自动守护），按 `Win + D` 显示桌面或点击桌面空白处**绝不消失在壁纸后面**，拖入普通应用窗口时正常覆盖不抢焦点；
  - 彻底解决多屏不同缩放比例（如主屏 125% + 副屏 100%）导致的右侧裁切与模糊问题。
- **绿 / 黄 / 红语义硬件圆环**
  - 平滑抗锯齿圆形仪表盘实时展示 **内存剩余、CPU 负载、NVIDIA 显存与温度（无 N 卡自动优雅降级）、磁盘剩余空间**，按健康度自动区分绿 / 黄 / 红。
- **动态 AI 员工实时工位厅**
  - **工作中（冰晶蓝）**：微浮头像 + 旋转轨道光弧 + 呼吸状态点 + 底边流光进度条；
  - **待拍板分级催办**：3 分钟内暖琥珀提醒，**超过设定阈值（默认 3 分钟）自动转红告警**；
  - **实时协作关系条**：自动提取 Agent 间协作流并绘制流动箭头（`A ──▶ B`）；
  - **四部门组织树工位**：每部门顶排突出「领队 / 总管」徽章 + 组织连线 + 下方整齐两行队员大工位；
  - **一键直达 Orca 当前对话**：点击任意进展大卡、工位头像或协作条，自动切入 Orca 中该员工的当前对话页。
- **独立单屏黑金渐变壁纸 & 图标自动归位**
  - `generate_wallpaper.py` 支持生成竖屏与横屏两套曜石黑金渐变壁纸；
  - `apply_wallpaper.ps1` 通过 Windows `IDesktopWallpaper` COM 接口仅替换指定显示器壁纸，不影响其他屏幕；
  - `realign_desktop.ps1` 按 `config.json` 配置自动把桌面图标排入顶部或左侧分区。

---

## 快速体验（零依赖演示模式）

无需安装 Orca，克隆即可运行完整交互效果：

```bash
git clone https://github.com/spiderXW/orca-vertical-studio.git
cd orca-vertical-studio
pip install -r requirements.txt

# 启动演示模式（自动识别竖屏或横屏）
python orca_vertical_studio.pyw --demo
```

也可以直接双击 `start_demo.bat`。

### 横竖屏与停靠位置命令行参数

```bash
# 竖屏：停靠在顶部图标区下方
python orca_vertical_studio.pyw --demo --orientation portrait --position bottom

# 横屏：停靠在右侧（左侧留给桌面图标）
python orca_vertical_studio.pyw --demo --orientation landscape --position right

# 横屏：停靠左侧 / 底部 / 全屏
python orca_vertical_studio.pyw --demo --orientation landscape --position left
python orca_vertical_studio.pyw --demo --orientation landscape --position bottom
python orca_vertical_studio.pyw --demo --orientation landscape --position full

# 指定放到第几块显示器（0, 1, 2...）
python orca_vertical_studio.pyw --demo --monitor 0
```

---

## 接入真实 Orca 多智能体环境

1. 复制 `config.example.json` 为 `config.json`（已加入 `.gitignore`，个人配置不会误传 Git）；
2. 将 `"mode"` 改为 `"orca"`，并按需填写：
   - `orca.status_api`：本地状态 JSON 接口地址；
   - `orca.orca_cli`：`orca` 命令路径（用于点击工位直达对应对话）；
   - `orca.avatars_dir`：可选，存放 `<员工名>.png/.jpg` 自定义头像目录；
   - `departments`：你的自定义部门名称、领队与成员映射；
3. 双击 `start_studio.bat` 启动（可将快捷方式放入 `shell:startup` 实现开机自启）。

---

## 可选：生成单屏壁纸与一键归位桌面图标

```powershell
# 1. 生成竖屏（1080x1920）或横屏（2560x1440）黑金渐变壁纸
python generate_wallpaper.py --orientation portrait --width 1080 --height 1920
# python generate_wallpaper.py --orientation landscape --width 2560 --height 1440

# 2. 仅应用到指定竖屏或横屏显示器
powershell -ExecutionPolicy Bypass -File .\apply_wallpaper.ps1 -WallpaperPath .\generated_wallpaper_portrait.png -MonitorMode portrait

# 3. 将桌面图标自动归位到顶部或左侧分区
powershell -ExecutionPolicy Bypass -File .\realign_desktop.ps1 -MonitorMode portrait -Edge top
```

---

## 开源协议

[MIT License](./LICENSE) © 2026 spiderXW
