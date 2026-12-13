# Ark Keyboard · 打字练习与测速（26.12.0.1）

全新的打字软件。**业务逻辑 100% 写在 `Ark Keyboard.ac` 里**，Go 宿主只负责窗口、
WebView2 与状态转发；界面外观由 `/kit/aftcode.css`（FastSkin · Apple HIG）统一。
内容体系参考打字鸭：课程分类 → 关卡地图 → 分级词库 → 指法教程 → 实战挑战。

---

## 怎么跑

| 方式 | 操作 |
|---|---|
| 双击（推荐） | `启动ArkKeyboard.bat` 或 `arkkeyboard.exe` |
| 桌面 | `Ark Keyboard.url`（快捷方式）/ `Ark Keyboard.bat`（保底启动脚本） |
| 命令行 | `arkkeyboard.exe "Ark Keyboard.ac"` |
| 只检查脚本 | `0.1.008/bin/aftc.exe check "Ark Keyboard.ac"` |

依赖：Microsoft Edge WebView2 Runtime（Win10/11 通常已内置）。`WebView2Loader.dll`
已随包提供；若 WebView2 不可用，宿主会退回系统浏览器打开同一页面。
**零联网、零外链、零安装**，数据只写本地 `data/` 目录。
桌面没有用 `.lnk`：工具安全策略禁止 COM 快捷方式，改用标准 `.url` + GBK 编码 `.bat` 双保险。

## 目录

| 文件 | 作用 |
|---|---|
| `Ark Keyboard.ac` | **应用本体**：26 门课程、210 词条、教程、判定、计分、成绩与全部界面声明 |
| `arkkeyboard.exe` | Go + WebView2 宿主（业务无关） |
| `WebView2Loader.dll` / `ark-keyboard.ico` | 加载器与 7 尺寸图标 |
| `启动ArkKeyboard.bat` | 双击启动，不弹控制台 |
| `data/records.tsv` | 成绩（7 字段，`\|` 分隔） |
| `data/progress.tsv` | 已通关课程名 |
| `data/mistakes.tsv` | 每轮错键序列，供「错字本」课程编排 |
| `preview*.png` | 六页实机截图 |
| `README.md` | 本文 |

## 内容（参考打字鸭）

| 分组 | 内容 |
|---|---|
| 26 门课程 / 8 分类 | 标准指法、英文单词、英文文章、拼音中文、编程代码、数字与符号、实战挑战、自定义 |
| 分级词库 210 词 | KET / 初中 / 高中 / 四级 / 六级 / 编程词汇各 30 词，练习页实时提示中文词义 |
| 文章与代码 | 5 篇英文短文、5 段 Python、4 段 JavaScript、4 段 SQL、代码符号专项 |
| 12 课时教程 | 坐姿手位 → 逐个基准键 → 上下排 → 数字符号 → 盲打节奏 → 单词文章 → 速度与错字本 |
| 26 关地图 | 每门课一关，结算后自动记录进度，侧栏常显「N / 26」 |
| 实战 | 错字本（自动编排高频错字）、每日挑战（按日期固定文章）、自定义文本 |

## 打字区与打击感

- **每个字符一个实心方框**：待打是灰底灰字，打对变**蓝底白字**，打错变**红底白字**，当前字符保留灰框并加蓝色指示条。
- 正确键：字符弹一下（scale 1→1.16→1）+ 蓝色光晕 + 清脆音，音高随连击升高；连击数字同步弹跳。
- 错误键：字符左右抖动 + 屏幕边缘红色闪一下 + 低频双音。
- 每 10 连击：三连音 + 「连击 ×N」提示（可在设置里关）。结算：三连音 + 成绩卡片。
- 键盘：**标准 ANSI QWERTY 比例**（15u 网格、Tab 1.5u / Caps 1.75u / Shift 2.25u / 空格 6.25u），
  统一灰键帽，目标键淡蓝描边，按下时下沉 2px；不再有手指彩条与花哨渐变。
- **电脑端页面导航统一左侧栏**（200px / 项高 36），手机形态才沉到底部；这是 Aft Code 全体系规范，
  Ark Keyboard / Aft Code IDE / Control Lab / 文档站规范四处一致。

## 页面与快捷键

| 页面 | 内容 |
|---|---|
| 练习 | 指标条、逐字符实心框、标准键盘、词义提示、开始/换一句/重置 |
| 成绩 | 最佳 / 平均 / 次数、最近 12 次趋势、成绩列表、灰阶错误热力图 |
| 课程 | 分类 chips、26 门课程、当前课程说明、模式与时长 |
| 教程 | 12 课时列表、讲义、26 关地图、每课练习入口、每日挑战 / 错字本 |
| 设置 | 严格模式、按键音、显示键盘、连击提示、自定义文本、成绩清空 / 导出 |

| 键 | 作用 |
|---|---|
| 任意字符键 | 开始计时并判定（不需要点「开始」） |
| `Backspace` | 退格；严格模式下必须先删掉错字 |
| `Esc` | 重置本轮 |
| `Tab` | 换一句 |
| `Enter` | 提前结算；结算后再按重开 |
| `Ctrl` / `Alt` / `Win` 组合 | 不拦截，系统快捷键正常使用 |

## 架构

```
Ark Keyboard.ac ──lexer/parser/compiler──▶ 字节码 VM ──UICmd──▶ kbHost（只存状态）
       ▲                                                          │
       └──────── /api/event（同步返回处理后的状态）◀── keydown ──────┤
                                                                  ▼
                                     WebView2 ── /api/state ──▶ 通用状态渲染器
```

- 事件完成通知：宿主实现可选 `EventDone()`，VM 每次回调跑完通知一次，
  `/api/event` 才能把最新状态**同步**回前端，逐键反馈不等轮询。
- 跨事件状态：`Global_Set` / `Global_Get`。事件回调是独立栈帧，普通赋值只活一帧。
- UI 指令：`UI_Key` / `UI_Type` / `UI_Keyboard` / `UI_Chart` / `UI_Metric` /
  `UI_Beep` / `UI_Focus` / `UI_Chips` / `UI_List`，旧宿主收到未知 Op 直接忽略，向后兼容。
- 判定修正：按键**大小写敏感**（代码片段与英文文章里有大写字母），只有热力图把错键归一成小写。

## 验收

| 项目 | 结果 |
|---|---|
| `aftc check "Ark Keyboard.ac"` | 通过（173 条顶层语句，0 动态解析提示） |
| `aftc run "Ark Keyboard.ac"` | 通过（UIMemory 后端） |
| `tests/probe_arkkeyboard.py` | **117 / 117**（逐键、严格模式、退格、连击里程碑、结算、三个数据文件、课程分类、教程、关卡、静态能力） |
| `go test ./...` | 通过 |
| `tests/diff_test.py` | 44 / 44 |
| `probe_style_compiler.py` / `probe_shell.py` | 38 / 38、49 / 49 |
| `probe_ide_perf.py` / `probe_anim_speed.py` | 81 / 81、29 / 29 |
| 文档站 `check_docs.py` / `gen_nav.py --check` | 19 页全通过 |
| 界面 | Edge headless 1320×900 实拍六页，无溢出、无空白槽；IDE / Control Lab 侧栏另拍实机图 |

复现端到端探针：

```bash
AFT_KB_PORT=18731 AFT_KB_PROBE=1 arkkeyboard.exe "Ark Keyboard.ac"
python 0.1.008/tests/probe_arkkeyboard.py 18731
curl -X POST http://127.0.0.1:18731/api/quit    # 探针结束后优雅退出
```

## 边界（明确不做的事）

- 这是**打字练习 / 测速**，不是中文输入法：拼音课程练习的是拼音字母串，不做上屏候选。
- 热力图只统计能安全作为 JSON 键的字符（字母、数字、常见标点），Shift 组合字符不单列。
- 计时从**第一个字符键**开始，最短定时 30 秒；三个数据文件不加密、不上传。
- 声音反馈由页面 WebAudio 合成，无音频资源文件；系统静音时自然无声。
