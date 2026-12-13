# -*- coding: utf-8 -*-
"""Aqua Pen 0.0.001 自检：不开对话框，直接验证核心行为。

用法：py -3 tools/selfcheck.py
"""
import importlib.util
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "Aqua Pen 0.0.001.py")

spec = importlib.util.spec_from_file_location("aquapen_main", MAIN)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

app = mod.AquaPen()
results = []
work = tempfile.mkdtemp(prefix="aquapen-check-")


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))


def run():
    try:
        # 输入与统计
        app._insert_content("")
        app._insert_content("你好 世界\n第二行")
        app._update_count()
        check("字数统计", "7 字" in app.count_lbl.cget("text"),
              app.count_lbl.cget("text"))
        check("行数统计", "2 行" in app.count_lbl.cget("text"),
              app.count_lbl.cget("text"))

        # 撤销
        app.text.insert("end-1c", "\n第三行")
        app.text.edit_undo()
        check("撤销", "第三行" not in app._content(), app._content()[-12:])

        # 保存 UTF-8
        path = os.path.join(work, "稿件.txt")
        app.path = path
        app.dirty = True
        ok = app.save_file()
        check("保存成功", ok and os.path.exists(path), str(ok))
        with open(path, "r", encoding="utf-8") as f:
            saved = f.read()
        check("保存内容", saved == app._content(), repr(saved[:20]))
        check("保存后标记清除", app.dirty is False, str(app.dirty))

        # 打开 GB18030
        gbk = os.path.join(work, "gbk.txt")
        with open(gbk, "wb") as f:
            f.write("旧电脑的稿子。\n第二段".encode("gb18030"))
        app.load_path(gbk)
        check("GB18030 解码", app._content().startswith("旧电脑的稿子。"),
              app._content()[:12])
        check("打开后路径", app.path == gbk, str(app.path))

        # 打开 UTF-8 BOM
        bom = os.path.join(work, "bom.txt")
        with open(bom, "wb") as f:
            f.write(b"\xef\xbb\xbf" + "带 BOM 的稿子".encode("utf-8"))
        app.load_path(bom)
        check("UTF-8 BOM 解码", app._content() == "带 BOM 的稿子",
              repr(app._content()))

        # 草稿写入与读取
        app.text.insert("end", " 草稿标记")
        app.dirty = True
        app._save_draft()
        check("草稿文件", os.path.exists(mod.DRAFT_TXT), mod.DRAFT_TXT)
        with open(mod.DRAFT_TXT, encoding="utf-8") as f:
            draft = f.read()
        check("草稿内容", "草稿标记" in draft, draft[-8:])
        app._clear_draft()
        check("草稿清理", not os.path.exists(mod.DRAFT_TXT), "")

        # 字号
        before = app.font_size
        app.set_font_size(1)
        check("字号增大", app.font_size == before + 1, str(app.font_size))
        app.set_font_size(-1)
        check("字号减小", app.font_size == before, str(app.font_size))

        # 全屏
        app.toggle_fullscreen()
        check("进入全屏", app.fullscreen is True, str(app.fullscreen))
        app.root.update()
        check("全屏尺寸", app.root.winfo_width() >= app.root.winfo_screenwidth() - 2,
              f"{app.root.winfo_width()}x{app.root.winfo_height()}")
        app.toggle_fullscreen()
        check("退出全屏", app.fullscreen is False, str(app.fullscreen))
        app.root.update()

        # 打字机居中不报错
        app.text.mark_set("insert", "end-1c")
        app._keep_caret()
        check("光标居中无异常", True, "")

        # 空文稿提示
        app._insert_content("")
        app._sync_hint()
        check("空稿提示可见", app._hint_visible is True, str(app._hint_visible))
    except Exception as exc:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        check("运行异常", False, repr(exc))
    finally:
        for name, ok, detail in results:
            print(f"{'PASS' if ok else 'FAIL'}  {name}  {detail}")
        failed = sum(1 for _, ok, _ in results if not ok)
        print(f"RESULT {len(results) - failed}/{len(results)} passed")
        app.root.destroy()


app.root.after(300, run)
app.run()