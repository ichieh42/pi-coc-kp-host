#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""music.py 的测试：参数校验、状态机、--dry-run 的平台动作顺序。

运行：python skills/coc-start/test/music.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "music.py"

VIDEO = "https://www.youtube.com/watch?v=abcdefghijk"
OTHER = "https://youtu.be/zzzzzzzzzz"


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def dry_run_lines(result: subprocess.CompletedProcess[str]) -> list[str]:
    """--dry-run 时脚本把平台动作打在 stderr，用来断言顺序。"""
    return [line.strip() for line in result.stderr.splitlines() if line.startswith("[dry-run]")]


class MusicTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.state = str(Path(self.temp.name) / "state.json")

    def music(self, *args: str) -> subprocess.CompletedProcess[str]:
        return run(*args, "--state-file", self.state, "--dry-run")

    def read_state(self) -> dict:
        return json.loads(Path(self.state).read_text(encoding="utf-8"))

    def test_rejects_unknown_action(self):
        result = run("open", "--dry-run")
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)

    def test_play_and_switch_need_url(self):
        for action in ("play", "switch"):
            result = self.music(action)
            self.assertEqual(result.returncode, 2)
            self.assertIn("需要 --url", result.stderr)
            self.assertEqual(dry_run_lines(result), [])

    def test_play_opens_link_and_records_state(self):
        result = self.music("play", "--url", VIDEO)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(dry_run_lines(result), ["[dry-run] close", f"[dry-run] open {VIDEO}"])
        self.assertEqual(result.stdout.strip(), f"已打开配乐：{VIDEO}")
        self.assertEqual(self.read_state(), {"url": VIDEO, "muted": False})

    def test_switch_closes_previous_tab_first(self):
        self.music("play", "--url", VIDEO)
        result = self.music("switch", "--url", OTHER)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(dry_run_lines(result), ["[dry-run] close abcdefghijk", f"[dry-run] open {OTHER}"])

    def test_cut_resume_stop(self):
        self.music("play", "--url", VIDEO)

        cut = self.music("cut")
        self.assertEqual(dry_run_lines(cut), ["[dry-run] mute true"])
        self.assertEqual(cut.stdout.strip(), "已静音。")

        resume = self.music("resume")
        self.assertEqual(dry_run_lines(resume), ["[dry-run] mute false"])
        self.assertEqual(resume.stdout.strip(), "已恢复声音。")

        stop = self.music("stop")
        self.assertEqual(dry_run_lines(stop), ["[dry-run] mute true", "[dry-run] close abcdefghijk"])
        self.assertEqual(stop.stdout.strip(), "配乐已停止并静音。")
        self.assertEqual(self.read_state(), {"url": "", "muted": True})

    def test_repeated_cut_does_not_touch_platform(self):
        self.music("cut")
        again = self.music("cut")
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertEqual(dry_run_lines(again), [])
        self.assertEqual(again.stdout.strip(), "已静音。")

    def test_broken_state_file_counts_as_idle(self):
        Path(self.state).write_text("not json", encoding="utf-8")
        result = self.music("play", "--url", VIDEO)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(dry_run_lines(result), ["[dry-run] close", f"[dry-run] open {VIDEO}"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
