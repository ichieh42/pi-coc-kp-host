#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""roll.py 的测试：骰子表达式、成功等级、难度缩放、奖励/惩罚骰与 CLI 输出。

运行：python skills/coc-start/test/roll.py
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "roll.py"
sys.path.insert(0, str(SKILL / "scripts"))

import roll  # noqa: E402

LEVELS = ("大成功", "大失败", "失败", "极难成功", "困难成功", "常规成功")


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


class ScriptedRNG:
    """按脚本吐出骰值，用来把随机检定变成可断言的用例。"""

    def __init__(self, values):
        self.values = list(values)

    def randint(self, low, high):
        value = self.values.pop(0)
        assert low <= value <= high, f"脚本化骰值 {value} 不在 {low}-{high}"
        return value


class RollExprTest(unittest.TestCase):
    def test_formats(self):
        self.assertRegex(roll.roll_expr("d100")[0], r"^1d100: \d+$")
        self.assertRegex(roll.roll_expr("1d6")[0], r"^1d6: [1-6]$")
        self.assertRegex(roll.roll_expr("2d6")[0], r"^2d6: [1-6], [1-6]$")
        self.assertRegex(roll.roll_expr("1d4+2")[0], r"^1d4: [1-4] \+ 2$")
        self.assertRegex(roll.roll_expr("1d6-1")[0], r"^1d6: [1-6] - 1$")

    def test_totals_stay_in_range(self):
        for expr, low, high in (("d100", 1, 100), ("2d6", 2, 12), ("1d4+2", 3, 6), ("1d6-1", 0, 5)):
            for _ in range(50):
                total = roll.roll_expr(expr)[1]
                self.assertGreaterEqual(total, low, expr)
                self.assertLessEqual(total, high, expr)

    def test_case_and_whitespace(self):
        self.assertRegex(roll.roll_expr(" 3D6 ")[0], r"^3d6: ")

    def test_rejects_bad_expressions(self):
        for expr in ("abc", "", "1d", "2d6+", "0d6", "101d6", "1d1", "1d1001"):
            with self.assertRaises(roll.UsageError, msg=f"表达式「{expr}」应当报错"):
                roll.roll_expr(expr)


class SuccessLevelTest(unittest.TestCase):
    def test_critical(self):
        self.assertEqual(roll.success_level(1, 50, 50), "大成功")
        self.assertEqual(roll.success_level(1, 5, 5), "大成功")

    def test_fumble(self):
        self.assertEqual(roll.success_level(100, 50, 50), "大失败")
        self.assertEqual(roll.success_level(96, 40, 40), "大失败")
        self.assertEqual(roll.success_level(95, 40, 40), "失败")
        self.assertEqual(roll.success_level(96, 60, 60), "失败")

    def test_levels_use_skill_value(self):
        self.assertEqual(roll.success_level(30, 50, 50), "常规成功")
        self.assertEqual(roll.success_level(25, 50, 50), "困难成功")
        self.assertEqual(roll.success_level(26, 50, 50), "常规成功")
        self.assertEqual(roll.success_level(10, 50, 50), "极难成功")
        self.assertEqual(roll.success_level(11, 50, 50), "困难成功")
        self.assertEqual(roll.success_level(51, 50, 50), "失败")


class EffectiveValueTest(unittest.TestCase):
    def test_scaling(self):
        self.assertEqual(roll.effective_value(50, "regular"), 50)
        self.assertEqual(roll.effective_value(50, "hard"), 25)
        self.assertEqual(roll.effective_value(50, "extreme"), 10)
        self.assertEqual(roll.effective_value(3, "extreme"), 1)
        self.assertEqual(roll.effective_value(1, "hard"), 1)


class RollD100Test(unittest.TestCase):
    def setUp(self):
        original = roll.RNG
        self.addCleanup(setattr, roll, "RNG", original)

    def test_bonus_keeps_lowest(self):
        roll.RNG = ScriptedRNG([5, 0, 5, 7])
        picked, candidates = roll.roll_d100(2, 0)
        self.assertEqual(candidates, [5, 55, 75])
        self.assertEqual(picked, 5)

    def test_penalty_keeps_highest(self):
        roll.RNG = ScriptedRNG([2, 0, 0, 9])
        picked, candidates = roll.roll_d100(0, 2)
        self.assertEqual(candidates, [2, 2, 92])
        self.assertEqual(picked, 92)

    def test_one_cancels_one(self):
        roll.RNG = ScriptedRNG([7, 3])
        picked, candidates = roll.roll_d100(1, 1)
        self.assertEqual(candidates, [37])
        self.assertEqual(picked, 37)

    def test_double_zero_is_hundred(self):
        roll.RNG = ScriptedRNG([0, 0])
        self.assertEqual(roll.roll_d100(0, 0), (100, [100]))

    def test_roll_stays_in_range(self):
        for bonus, penalty in ((0, 0), (2, 0), (0, 2), (1, 0), (0, 1)):
            for _ in range(50):
                picked, candidates = roll.roll_d100(bonus, penalty)
                self.assertTrue(1 <= picked <= 100, picked)
                self.assertTrue(all(1 <= value <= 100 for value in candidates), candidates)

    def test_text(self):
        self.assertEqual(roll.d100_text(37, [37], 0, 0), "1D100 = 37")
        self.assertEqual(roll.d100_text(37, [37], 1, 1), "1D100 = 37（奖励与惩罚相抵）")
        self.assertEqual(roll.d100_text(21, [53, 21], 2, 0), "1D100 = 21（奖励骰 2：53、21 → 取低）")
        self.assertEqual(roll.d100_text(92, [2, 92], 0, 1), "1D100 = 92（惩罚骰 1：2、92 → 取高）")


class RollCliTest(unittest.TestCase):
    def test_roll_prints_each_die_and_total(self):
        result = run("roll", "1d6")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"^1d6: [1-6]; total = [1-6]\r?\n$")

    def test_roll_supports_common_expressions(self):
        self.assertRegex(run("roll", "d100").stdout, r"^1d100: \d+; total = \d+\r?\n$")
        self.assertRegex(run("roll", "2d6").stdout, r"^2d6: [1-6], [1-6]; total = \d+\r?\n$")
        self.assertRegex(run("roll", "1d4+2").stdout, r"^1d4: [1-4] \+ 2; total = [3-6]\r?\n$")
        self.assertRegex(run("roll", "3D6").stdout, r"^3d6: ")

    def test_bad_expression_exits_2(self):
        for expr in ("abc", "", "1d", "0d6", "101d6", "1d1"):
            result = run("roll", expr)
            self.assertEqual(result.returncode, 2, f"表达式「{expr}」应当失败")
            self.assertRegex(result.stderr, r"骰子表达式只支持|超出范围")

    def test_check_prints_value_target_and_level(self):
        result = run("check", "--value", "50", "--label", "图书馆使用")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, r"^过【图书馆使用】检定，数值 50。1D100 = \d+。结果：.+。\r?\n$")
        level = re.search(r"结果：(.+)。", result.stdout)
        self.assertIn(level.group(1) if level else "", LEVELS)

    def test_check_defaults_label(self):
        self.assertRegex(run("check", "--value", "55").stdout, r"^过【检定】检定，数值 55。")

    def test_check_scales_target_for_hard_and_extreme(self):
        self.assertIn("（hard，目标 30）", run("check", "--value", "60", "--difficulty", "hard").stdout)
        self.assertIn("（extreme，目标 12）", run("check", "--value", "60", "--difficulty", "extreme").stdout)

    def test_check_reports_bonus_and_penalty(self):
        self.assertIn("奖励骰 2：", run("check", "--value", "50", "--bonus", "2").stdout)
        self.assertIn("惩罚骰 2：", run("check", "--value", "50", "--penalty", "2").stdout)
        self.assertRegex(
            run("check", "--value", "50", "--bonus", "1", "--penalty", "1").stdout,
            r"1D100 = \d+（奖励与惩罚相抵）",
        )

    def test_check_rejects_out_of_range_values(self):
        zero = run("check", "--value", "0")
        self.assertEqual(zero.returncode, 2)
        self.assertIn("技能值须在 1-100", zero.stderr)

        bonus = run("check", "--value", "50", "--bonus", "3")
        self.assertEqual(bonus.returncode, 2)
        self.assertIn("奖励/惩罚骰须在 0-2", bonus.stderr)

    def test_check_results_stay_in_range(self):
        for _ in range(20):
            result = run("check", "--value", "70", "--difficulty", "hard")
            self.assertEqual(result.returncode, 0, result.stderr)
            picked = int(re.search(r"1D100 = (\d+)", result.stdout).group(1))
            self.assertTrue(1 <= picked <= 100, picked)
            self.assertIn(re.search(r"结果：(.+)。", result.stdout).group(1), LEVELS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
