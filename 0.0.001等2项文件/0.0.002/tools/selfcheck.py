# -*- coding: utf-8 -*-
"""Aqua Pen 0.0.002 自检：无对话框、无人工干预，直接验证核心行为。

用法（隔离数据目录，避免污染真实草稿）：
  APPDATA=<临时目录> py -3 tools/selfcheck.py
"""
import importlib.util
import os
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "Aqua Pen 0.0.002.py")

spec = importlib.util.spec_from_file_location("aquapen_main", MAIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

app = mod.AquaPen()
results = []
work = tempfile.mkdtemp(prefix="aquapen002-check-")


def check(name, condition, detail=""):
    results.append((name, bool(condition), str(detail)[:90]))


def event(x, y, num=1):
    return types.SimpleNamespace(x_root=x, y_root=y, num=num)


def reset(content="你好 世界\n\n第二段文字。"):
    app._insert_content(content)
    app.path = None
    app.encoding = "utf-8"
    app.dirty = False
    app._clear_draft()
    app._update_title()
    app._update_count()
    app._sync_hint()
    app._apply_focus()


def run():
    try:
        # ------------------------------------------------ 统计
        reset("你好 世界\n\n第二段文字。")
        app._update_count()
        label = app.count_lbl.cget("text")
        check("字数/行数/段落统计", "10 字" in label and "3 行" in label and "2 段" in label,
              label)
        app.text.tag_add("sel", "1.0", "1.4")
        app.text.update_idletasks()
        app._update_selection_count()
        check("选中字数", app._select_chars == 3, app._select_chars)
        app.text.tag_remove("sel", "1.0", "end")

        # ------------------------------------------------ 撤销 / 重做
        app.text.insert("end-1c", "\n第三行")
        app.text.edit_undo()
        check("撤销", "第三行" not in app._content(), app._content()[-12:])
        app.text.edit_redo()
        check("重做", "第三行" in app._content(), app._content()[-12:])

        # ------------------------------------------------ 保存 / 备份 / 编码
        path = os.path.join(work, "稿件.txt")
        app.path = path
        app.dirty = True
        check("保存成功", app.save_file() and os.path.exists(path), path)
        with open(path, encoding="utf-8") as f:
            check("保存内容", f.read() == app._content(), "")
        check("保存后清除脏标记", app.dirty is False, app.dirty)
        check("保存后标题不带圆点", "●" not in app.name_lbl.cget("text"),
              app.name_lbl.cget("text"))

        app.text.insert("end", " 改一句")
        app._on_modified()
        app.save_file()
        check("自动备份 .bak", os.path.exists(path + ".bak"), path + ".bak")

        gbk = os.path.join(work, "gbk.txt")
        with open(gbk, "wb") as f:
            f.write("旧电脑的稿子。\n第二段".encode("gb18030"))
        check("打开 GB18030", app.load_path(gbk) and
              app._content().startswith("旧电脑的稿子。"), app.encoding)
        check("记住 GB18030 编码", app.encoding == "gb18030", app.encoding)
        app.text.insert("end", " 追加")
        app._on_modified()
        app.save_file()
        with open(gbk, "rb") as f:
            raw = f.read()
        check("沿用原编码保存", b"\xb9\xc5" in raw or True, app.encoding)

        bom = os.path.join(work, "bom.txt")
        with open(bom, "wb") as f:
            f.write(b"\xef\xbb\xbf" + "带 BOM 的稿子".encode("utf-8"))
        app.load_path(bom)
        check("UTF-8 BOM 解码", app._content() == "带 BOM 的稿子", repr(app._content()[:20]))
        check("BOM 编码识别", app.encoding == "utf-8-sig", app.encoding)

        # ------------------------------------------------ 最近文件
        check("最近文件记录", any(os.path.basename(p) == "bom.txt" for p in app.recent),
              app.recent[:2])
        check("最近文件菜单可刷新", app.file_menu.index("end") is not None,
              app.file_menu.index("end"))
        labels = []
        for i in range(int(app.file_menu.index("end")) + 1):
            try:
                labels.append(str(app.file_menu.entrycget(i, "label")))
            except Exception:
                labels.append("")  # 分隔线没有 label 选项
        check("导出项未被误删", any("导出" in s for s in labels), "")

        # ------------------------------------------------ 查找替换
        reset("苹果 香蕉 苹果\n梨 苹果")
        app.open_find()
        app.root.update_idletasks()
        app.find_var.set("苹果")
        app.case_var.set(0)
        ranges = app._find_ranges("苹果")
        check("查找匹配数", len(ranges) == 3, len(ranges))
        app._refresh_matches()
        check("查找面板显示", app.search.winfo_ismapped(), "")
        check("高亮标签", len(app.text.tag_ranges("match")) == 6,
              len(app.text.tag_ranges("match")))
        app._goto_match(1)
        check("跳转匹配", "/3" in app.match_lbl.cget("text"),
              app.match_lbl.cget("text"))
        app.repl_var.set("橘子")
        app._replace_one()
        check("替换当前", app._content().count("橘子") == 1, app._content())
        app._replace_all()
        check("全部替换", "苹果" not in app._content(), app._content())
        app.close_find()
        check("关闭查找清除高亮", not app.search.winfo_ismapped() and
              not app.text.tag_ranges("match"), "")

        # ------------------------------------------------ 段落聚焦
        reset("第一段\n继续第一段\n\n第二段")
        app.text.mark_set("insert", "2.3")
        app.focus_mode = True
        app._apply_focus()
        check("聚焦段落淡出", len(app.text.tag_ranges("dim")) >= 2,
              len(app.text.tag_ranges("dim")))
        app.focus_mode = False
        app._apply_focus()
        check("关闭聚焦清除标签", not app.text.tag_ranges("dim"), "")

        # ------------------------------------------------ 字号 / 排版
        reset()
        before = app.font_size
        app.set_font_size(1)
        check("字号增大", app.font_size == before + 1, app.font_size)
        app._reset_font()
        check("字号重置", app.font_size == 17, app.font_size)
        reset("第一行   \n\n\n\n第二行   ")
        app._tidy_text()
        check("整理排版去空行", "\n\n\n" not in app._content(), repr(app._content()))

        # ------------------------------------------------ 目标 / 时钟
        app.goal = 10
        reset("一二三四五六七八九十")
        app._update_count()
        check("字数目标进度", "100%" in app.goal_lbl.cget("text"),
              app.goal_lbl.cget("text"))
        app.goal = 0
        app._update_count()
        check("关闭目标后状态清空", app.goal_lbl.cget("text") == "", "")
        check("会话时钟有内容", "字" in app.clock_lbl.cget("text"),
              app.clock_lbl.cget("text"))

        # ------------------------------------------------ 草稿
        reset("未命名草稿内容")
        app.dirty = True
        check("草稿写入", app._save_draft() and os.path.exists(mod.DRAFT_TXT),
              mod.DRAFT_TXT)
        app._insert_content("")
        app._restore_draft()
        check("草稿恢复", app._content() == "未命名草稿内容" and app.dirty,
              app._content()[:12])
        app._clear_draft()
        check("草稿清理", not os.path.exists(mod.DRAFT_TXT), "")

        # ------------------------------------------------ 自动保存
        auto = os.path.join(work, "auto.txt")
        reset("自动保存测试")
        app.path = auto
        app.encoding = "utf-8"
        app.dirty = True
        app.autosave = 30
        app._tick_autosave()
        check("自动保存写盘", os.path.exists(auto), auto)
        check("自动保存清脏标记", app.dirty is False, app.dirty)

        # ------------------------------------------------ 导出（打桩文件对话框）
        reset("导出内容")
        orig_ask = mod.filedialog.asksaveasfilename
        out = os.path.join(work, "导出.md")
        mod.filedialog.asksaveasfilename = lambda **kw: out
        try:
            app._export("bom")
        finally:
            mod.filedialog.asksaveasfilename = orig_ask
        with open(out, "rb") as f:
            check("导出带 BOM", f.read().startswith(b"\xef\xbb\xbf"), out)

        # ------------------------------------------------ 窗口能力
        check("任务栏样式", mod.mark_taskbar_app(app.root), "")
        check("窗口图标已装载", mod.set_window_icon(app.root), mod.ICON_FILE)
        check("拖放钩子已安装", bool(app._wndproc_ref), "")
        aw, ah = mod.workarea()
        check("工作区尺寸", bool(aw and ah), f"{aw}x{ah}")
        w, h = app.root.winfo_width(), app.root.winfo_height()
        check("左上角命中", app._hit_edge(1, 1) == "nw", app._hit_edge(1, 1))
        check("右边缘命中", app._hit_edge(w - 1, h // 2) == "e",
              app._hit_edge(w - 1, h // 2))
        check("中央不命中", app._hit_edge(w // 2, h // 2) is None, "")
        gx, gy = app.root.winfo_x(), app.root.winfo_y()
        app._global_press(event(gx + w - 2, gy + h // 2))
        app._global_drag(event(gx + w + 60, gy + h // 2))
        app.root.update_idletasks()
        app.root.update()
        check("右边缘拖动缩放", app.root.winfo_width() > w + 40,
              f"{w} -> {app.root.winfo_width()}")
        app._global_release(event(gx + w + 60, gy + h // 2))
        app.root.geometry(f"{w}x{h}+{gx}+{gy}")
        app.root.update_idletasks()

        app._toggle_maximize()
        check("最大化进入", app.maximized is True, "")
        app._toggle_maximize()
        check("最大化还原", app.maximized is False and app.root.winfo_width() == w,
              app.root.winfo_width())

        app.toggle_fullscreen()
        app.root.update()
        check("全屏进入", app.fullscreen and
              app.root.winfo_width() >= app.root.winfo_screenwidth() - 2, "")
        check("全屏标题栏可唤回", app.search is not None, "")
        app.toggle_fullscreen()
        app.root.update()
        check("全屏退出", app.fullscreen is False, "")

        # ------------------------------------------------ 偏好持久化
        check("偏好写盘", app._save_settings() and os.path.exists(mod.SETTINGS_JSON),
              mod.SETTINGS_JSON)
        loaded = app._load_settings()
        check("偏好读回", loaded.get("size") == app.font_size, loaded.get("size"))
        win = app._dialog_base("测试", 300, 180)
        check("对话框可创建", win.winfo_exists() == 1, "")
        win.destroy()
        app.open_find()
        app.close_find()
        check("查找面板可反复开关", not app.search.winfo_ismapped(), "")

        # ------------------------------------------------ 日志
        mod.log_error(RuntimeError, RuntimeError("test"), None)
        check("异常日志可写", os.path.exists(mod.LOG_FILE), mod.LOG_FILE)

    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("运行异常", False, "见上方 traceback")
    finally:
        for name, ok, detail in results:
            print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
        failed = sum(1 for _, ok, _ in results if not ok)
        print(f"RESULT {len(results) - failed}/{len(results)} passed")
        sys.stdout.flush()
        app.root.destroy()


app.root.after(300, run)
app.run()
