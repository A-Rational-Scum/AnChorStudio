# Ark Bench · ASCII 字符画转换器（0.1.008 · 全栈 AC）

`Ark Bench` 现在是一个 **只由 `.ac` 文件构成** 的应用：
界面、页面切换、参数状态、事件处理全部写在 `Ark Bench.ac`。
图像 / 视频 / 跑分 / 系统信息 / 文件对话框由 **Aft Code 0.1.008 的 Go 后端**提供，
宿主是 `0.1.008/bin/arkbench.exe`（Go + WebView2，Apple Shell · 深色磨砂玻璃）。

---

## 目录

| 文件 | 作用 |
|---|---|
| `Ark Bench.ac` | **应用本体**（唯一 .ac）：四个页面、全部交互与流程 |
| `启动ArkBench.bat` | 双击启动（调用 0.1.008 的 arkbench.exe） |
| `preview.png` | 运行截图 |
| `README.md` | 本文 |

> 本目录不再包含任何 Python 文件；所有能力都在 0.1.008 后端。

---

## 怎么跑

```bash
# 目录：D:\AnChor\AnChor\Ark Bench
双击 启动ArkBench.bat

# 或手动：
"D:\AnChor\AnChor\Aft Code\0.1.008\bin\arkbench.exe" "D:\AnChor\AnChor\Ark Bench\Ark Bench.ac"

# 只做语法/语义检查：
"D:\AnChor\AnChor\Aft Code\0.1.008\bin\aftc.exe" check "Ark Bench.ac"
```

`arkbench.exe` 与 `WebView2Loader.dll` 位于 `0.1.008/bin/`。
如果 WebView2 环境异常，宿主会退回系统浏览器打开同一页面。

---

## 0.1.008 后端扩展（本次实现）

| 位置 | 内容 |
|---|---|
| `0.1.008/aftc-go/internal/vm/ark.go` | **Ark 后端能力**，注册为 AC 内置 |
| `0.1.008/aftc-go/internal/vm/builtin.go` | `default` 分支接入 `arkBuiltin`；`UI_Tabs` 的当前页改为写入 `Active` |
| `0.1.008/aftc-go/cmd/arkbench/` | 新宿主：窗口标题 / 1200×800 / 默认脚本 / 通用状态 UI |
| `0.1.008/aftc-go/cmd/arkbench/ui/` | 前端：通用 AC 状态渲染器（输入框 / 下拉 / 开关 / 滑杆 / 进度 / 卡片 / 文本） |

新增 AC 内置函数：

| 内置 | 签名 | 说明 |
|---|---|---|
| `Ark_Sys()` | → map | CPU / 核心 / 内存 / 系统 / 图像 / 视频，含 `text` 多行摘要 |
| `Ark_Img(...)` | 10 参数 | 图片 → ASCII（PNG/JPEG/GIF/BMP） |
| `Ark_Vid(...)` | 20 参数 | GIF 逐帧 / 其他视频走 ffmpeg → 文本字符帧 |
| `Ark_Bench()` | → map | 五个场景跑分，返回 `mark / letter / markText / scenes / scenesText` |
| `Ark_Pick(mode)` | `"open"` / `"save"` | 原生文件对话框，返回路径 |

重建后端：

```bash
cd "D:\AnChor\AnChor\Aft Code\0.1.008\aftc-go"
C:\Users\tianzhu\go-sdk\go\bin\go.exe build -o ../bin/arkbench.exe ./cmd/arkbench
C:\Users\tianzhu\go-sdk\go\bin\go.exe build -o ../bin/aftc.exe     ./cmd/aftc
```

---

## 功能对照（与原 Ark Bench 一致）

- **渲染**：输入文件、输出路径、字符列数、灰度字符表、反色、彩色输出、
  饱和度 / 对比度 / 色相偏移、输出形式、抽帧间隔、输出帧率、目标视频宽度、
  字符像素高度、自动字符像素、差异帧编码、工作线程、预览字符、预览帧上限、
  输出视频字体、保存到文件。
- **结果**：ASCII 预览、分阶段耗时与尺寸报告、清空。
- **跑分**：系统信息、ASCII MARK 总分与等级、五个场景分数 / CPS、进度条。
- **关于**：功能清单、设计系统、原播放器快捷键说明。
- **设计语言**：Win8 / Win10 / Win11 / 毛玻璃（Apple Shell 深色 / 磨砂玻璃）。

---

## 0.1.008 后端的边界

1. **视频文件（mp4 输出）**：0.1.008 后端当前输出「文本帧序列」；
   直接把字符画编码成 mp4 未实现（需要字体栅格化 + 编码器）。
   选择「视频文件」会明确提示改用文本帧序列。
2. **彩色输出**：AC 界面是文本输出，颜色不参与显示；亮度映射仍按彩色/灰度规则计算。
3. **视频解码**：GIF 用 Go 标准库逐帧；MP4 / AVI / MOV / MKV / WEBM
   自动寻找 ffmpeg（PATH 或常见安装位置，如 QQ 浏览器自带的 ffmpeg）。
   找不到 ffmpeg 时返回明确错误，不静默失败。
4. **长任务**：转换 / 跑分在 VM goroutine 中同步执行，WebView2 仍可重绘，
   但按钮要等结果回来；跑分五场景约 1–3 秒（Go 后端比 Python 版快很多）。