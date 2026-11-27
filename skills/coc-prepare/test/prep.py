#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""prep.py 的测试：模板目录读取、目录与模板生成、结构校验、模板自身一致性、CLI 退出码。

运行：python skills/coc-prepare/test/prep.py
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "prep.py"
sys.path.insert(0, str(SKILL / "scripts"))

import prep  # noqa: E402

DIRS = prep.PREP_DIRS
TEMPLATES = prep.load_templates()


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def messages_of(items, level: str) -> list[str]:
    return [message for item_level, message in items if item_level == level]


class TemplateTest(unittest.TestCase):
    def test_no_unresolved_placeholders(self):
        for rel, body in TEMPLATES.items():
            rendered = prep.render_template(body, "测试")
            self.assertNotIn("{scenario}", rendered, rel)
            self.assertNotIn("{pending}", rendered, rel)
            self.assertTrue(rendered.endswith("\n"), f"{rel} 应以换行结尾")

    def test_scenario_name_reaches_readme(self):
        self.assertIn("测试 · 备团工作区", prep.render_template(TEMPLATES["README.md"], "测试"))

    def test_required_markers_exist_in_their_templates(self):
        for rel, markers in prep.REQUIRED_MARKERS.items():
            self.assertIn(rel, TEMPLATES, f"必填段落表指向了不存在的模板 {rel}")
            rendered = prep.render_template(TEMPLATES[rel], "测试")
            for marker in markers:
                self.assertIn(marker, rendered, f"{rel} 的模板里没有「{marker}」，init 后 check 必报错")

    def test_fillable_templates_carry_the_pending_marker(self):
        for rel in prep.REQUIRED_MARKERS:
            rendered = prep.render_template(TEMPLATES[rel], "测试")
            self.assertIn(prep.PENDING, rendered, rel)


class TemplateDirTest(unittest.TestCase):
    def test_templates_live_in_the_skill_directory(self):
        self.assertEqual(prep.TEMPLATES_DIR, SKILL / "templates")
        self.assertTrue((prep.TEMPLATES_DIR / "README.md").is_file())
        self.assertIn("00_守秘人资料/模组框架.md", TEMPLATES)

    def test_load_templates_reads_any_directory_by_relative_path(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            (base / "子目录").mkdir()
            (base / "a.md").write_text("{scenario}\n", encoding="utf-8")
            (base / "子目录/b.md").write_text("正文\n", encoding="utf-8")
            self.assertEqual(prep.load_templates(base), {"a.md": "{scenario}\n", "子目录/b.md": "正文\n"})

    def test_missing_template_dir_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(prep.UsageError):
                prep.load_templates(Path(temp) / "不存在")

    def test_cli_reports_missing_template_dir(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            script = root / "skill" / "scripts" / "prep.py"
            script.parent.mkdir(parents=True)
            script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(script), "init", "--scenario", "失眠", "--root", str(root)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertIn("模板目录不存在", result.stderr)

    def test_body_is_not_embedded_in_the_script(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("PREP_TEMPLATES", source)
        self.assertIn("load_templates", source)


class ScenarioNameTest(unittest.TestCase):
    def test_accepts_normal_names(self):
        self.assertEqual(prep.assert_scenario_name("失眠"), "失眠")
        self.assertEqual(prep.assert_scenario_name("  失眠  "), "失眠")
        self.assertEqual(prep.assert_scenario_name("the-haunting"), "the-haunting")

    def test_rejects_empty(self):
        for raw in ("", "   "):
            with self.assertRaises(prep.UsageError, msg=f"「{raw}」应当报错"):
                prep.assert_scenario_name(raw)

    def test_rejects_path_escapes_and_separators(self):
        for raw in (".", "..", "../逃逸", "a/b", "a\\b", "a:b", "a*b", "a?b", 'a"b', "a<b", "a>b", "a|b"):
            with self.assertRaises(prep.UsageError, msg=f"「{raw}」应当报错"):
                prep.assert_scenario_name(raw)


class InitTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name
        self.dir = prep.campaign_dir(self.root, "失眠")

    def test_creates_dirs_and_templates(self):
        directory, created, skipped = prep.init_prep(self.root, "失眠")
        self.assertEqual(directory, self.dir)
        self.assertEqual(skipped, [])
        for rel in DIRS:
            self.assertTrue((self.dir / rel).is_dir(), f"缺少目录 {rel}")
        for rel in TEMPLATES:
            self.assertTrue((self.dir / rel).is_file(), f"缺少模板 {rel}")
        self.assertIn("00_守秘人资料/模组框架.md", created)
        self.assertIn("失眠", (self.dir / "README.md").read_text(encoding="utf-8"))

    def test_check_right_after_init_only_misses_the_module_file(self):
        prep.init_prep(self.root, "失眠")
        _, items = prep.check_prep(self.root, "失眠")
        self.assertEqual(messages_of(items, "error"), ["01_模组原文/ 还没有模组原件"])

    def test_second_init_keeps_handwritten_content(self):
        prep.init_prep(self.root, "失眠")
        frame = self.dir / "00_守秘人资料/模组框架.md"
        frame.write_text("# 模组框架\n\n## 地点索引\n\n- 老宅：门锁生锈。\n", encoding="utf-8")

        _, created, skipped = prep.init_prep(self.root, "失眠")
        self.assertEqual(created, [])
        self.assertIn("00_守秘人资料/模组框架.md", skipped)
        self.assertEqual(frame.read_text(encoding="utf-8"), "# 模组框架\n\n## 地点索引\n\n- 老宅：门锁生锈。\n")

    def test_force_rewrites_templates(self):
        prep.init_prep(self.root, "失眠")
        frame = self.dir / "00_守秘人资料/模组框架.md"
        frame.write_text("改过的内容", encoding="utf-8")

        prep.init_prep(self.root, "失眠", force=True)
        self.assertIn("# 模组框架", frame.read_text(encoding="utf-8"))


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name
        self.dir = prep.campaign_dir(self.root, "失眠")

    def test_missing_dirs_are_errors(self):
        self.dir.mkdir(parents=True)
        _, items = prep.check_prep(self.root, "失眠")
        errors = messages_of(items, "error")
        self.assertTrue(any("缺少目录 00_守秘人资料/" in message for message in errors), errors)
        self.assertTrue(any("缺少文件 00_守秘人资料/备团索引.md" in message for message in errors), errors)

    def test_missing_section_breaks_structure(self):
        prep.init_prep(self.root, "失眠")
        log = self.dir / "04_跑团记录/session_log.md"
        log.write_text("# 跑团记录\n\n## 当前停点\n\n停在这里。\n", encoding="utf-8")
        _, items = prep.check_prep(self.root, "失眠")
        self.assertTrue(
            any("session_log.md 缺少「状态记录」段落" in message for message in messages_of(items, "error")),
            messages_of(items, "error"),
        )

    def test_handout_not_indexed_is_a_warning(self):
        prep.init_prep(self.root, "失眠")
        (self.dir / "02_玩家资料/handouts/封面.png").write_text("x", encoding="utf-8")
        (self.dir / "01_模组原文/失眠.txt").write_text("原文", encoding="utf-8")
        _, items = prep.check_prep(self.root, "失眠")
        self.assertTrue(
            any("封面.png 没有写进备团索引" in message for message in messages_of(items, "warn")),
            messages_of(items, "warn"),
        )

    def test_indexed_handout_is_not_warned(self):
        prep.init_prep(self.root, "失眠")
        (self.dir / "02_玩家资料/handouts/封面.png").write_text("x", encoding="utf-8")
        (self.dir / "01_模组原文/失眠.txt").write_text("原文", encoding="utf-8")
        index = self.dir / "00_守秘人资料/备团索引.md"
        with index.open("a", encoding="utf-8") as handle:
            handle.write("\n| H1 | 封面.png | 是 | 开场 | 封面 |\n")

        _, items = prep.check_prep(self.root, "失眠")
        self.assertEqual(messages_of(items, "error"), [])
        self.assertFalse(any("封面.png" in message for message in messages_of(items, "warn")))

    def test_missing_txt_is_a_warning(self):
        prep.init_prep(self.root, "失眠")
        (self.dir / "01_模组原文/失眠.pdf").write_text("x", encoding="utf-8")
        _, items = prep.check_prep(self.root, "失眠")
        self.assertTrue(any("没有提取的 .txt" in message for message in messages_of(items, "warn")))


class CliTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = self.temp.name

    def test_check_on_uninitialized_campaign_exits_1(self):
        result = run("check", "--scenario", "失眠", "--root", self.root)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("战役目录不存在", result.stdout)

    def test_init_then_check_exits_0(self):
        init = run("init", "--scenario", "失眠", "--root", self.root)
        self.assertEqual(init.returncode, 0, init.stderr)
        self.assertIn("已生成", init.stdout)

        (Path(self.root) / "失眠" / "01_模组原文" / "失眠.txt").write_text("原文", encoding="utf-8")
        check = run("check", "--scenario", "失眠", "--root", self.root)
        self.assertEqual(check.returncode, 0, check.stdout)
        self.assertIn("结论：结构通过", check.stdout)

    def test_bad_arguments_exit_2(self):
        unknown = run("prepare", "--scenario", "失眠")
        self.assertEqual(unknown.returncode, 2)
        self.assertIn("用法", unknown.stderr)

        missing = run("init")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("缺少 --scenario", missing.stderr)

        escape = run("init", "--scenario", "../逃逸", "--root", self.root)
        self.assertEqual(escape.returncode, 2)
        self.assertIn("战役名", escape.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
