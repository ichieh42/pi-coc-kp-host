#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""investigator.py 的测试：模板文件、派生值、掷骰、背景条目、写卡与校验、CLI 退出码。

运行：python skills/coc-investigator/test/investigator.py
"""

from __future__ import annotations

import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "investigator.py"
sys.path.insert(0, str(SKILL / "scripts"))

import investigator as inv  # noqa: E402


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def sample_spec() -> dict:
    return {
        "kind": "investigator",
        "identity": {
            "name": "沈砚秋",
            "gender": "女",
            "age": 32,
            "occupation": "报社记者",
            "education": "大学（文学士）",
            "residence": "上海 法租界霞飞路",
            "hometown": "浙江 绍兴",
            "currentTime": "1925 年 9 月 14 日 傍晚",
        },
        "creditRating": {"value": 45, "lifestyle": "租住带家具的公寓，三餐有着落"},
        "characteristics": {"STR": 50, "CON": 55, "SIZ": 60, "DEX": 65, "APP": 55, "INT": 70, "POW": 50, "EDU": 80},
        "luck": 55,
        "occupationFormula": "EDU*4",
        "skills": [
            {"name": "信用评级", "value": 45, "kind": "occupation"},
            {"name": "侦查", "value": 70, "kind": "occupation"},
            {"name": "图书馆使用", "value": 65, "kind": "occupation"},
            {"name": "聆听", "value": 65, "kind": "occupation"},
            {"name": "说服", "value": 75, "kind": "occupation"},
            {"name": "母语（汉语）", "value": 80, "kind": "native"},
            {"name": "闪避", "value": 40, "kind": "interest"},
            {"name": "射击（手枪）", "value": 50, "kind": "interest"},
            {"name": "急救", "value": 30, "kind": "interest"},
            {"name": "心理学", "value": 20, "kind": "interest"},
        ],
        "appearance": "深灰呢子外套，袖口磨白；说话快而低沉。",
        "backstory": "绍兴长大，父亲是私塾先生，教她认字也教她不信鬼神。",
        "belongings": ["速记本", "柯达折叠相机", "妹妹寄来的明信片"],
        "background": {
            "appearance": "总把外套扣到最上一颗",
            "beliefs": "唯物论：超自然事件必有现实成因",
            "significantPerson": "失踪的妹妹",
            "location": "老宅后院的井台",
            "possession": "妹妹寄来的明信片",
            "trait": "不见到实物就不肯下结论",
        },
        "keyConnection": "significantPerson",
    }


class InvestigatorTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def write_spec(self, spec: dict, name: str = "card.json") -> Path:
        target = self.root / name
        target.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    # ---------------------------------------------------------------- 派生值

    def test_derived_damage_bonus_and_build(self):
        cases = [
            (50, 14, "-2", -2),
            (50, 15, "-1", -1),
            (60, 25, "0", 0),
            (60, 65, "+1D4", 1),
            (100, 65, "+1D6", 2),
            (140, 64, "+1D6", 2),
            (140, 65, "+2D6", 3),
            (140, 145, "+3D6", 4),
        ]
        for strength, size, bonus, build in cases:
            result = run(
                "derived", "--str", str(strength), "--con", "50", "--siz", str(size), "--dex", "50", "--pow", "50"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(f"伤害加值 {bonus}，体格 {build}", result.stdout)

    def test_derived_mov(self):
        def mov(strength: int, agility: int, size: int) -> int:
            result = run(
                "derived", "--str", str(strength), "--con", "50", "--siz", str(size), "--dex", str(agility), "--pow", "50"
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            match = re.search(r"MOV (\d+)", result.stdout)
            return int(match.group(1)) if match else -1

        self.assertEqual(mov(60, 50, 40), 9)
        self.assertEqual(mov(30, 30, 50), 7)
        self.assertEqual(mov(50, 50, 50), 8)
        self.assertEqual(mov(60, 40, 50), 8)
        self.assertEqual(mov(40, 60, 50), 8)

    # ------------------------------------------------------------------ 掷骰

    def test_spec_skeleton_leaves_fields_empty(self):
        out = self.root / "skeleton.json"
        result = run("spec", "--out", str(out), "--name", "沈砚秋")
        self.assertEqual(result.returncode, 0, result.stderr)
        skeleton = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(skeleton["identity"]["name"], "沈砚秋")
        self.assertEqual(skeleton["characteristics"]["EDU"], 0)
        self.assertEqual(skeleton["background"]["trait"], "")

    def test_roll_applies_age_adjustment_and_writes_back(self):
        spec = self.root / "card.json"
        self.assertEqual(run("spec", "--out", str(spec), "--name", "试验").returncode, 0)

        result = run("roll", "--spec", str(spec), "--age", "45")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("年龄调整（45 岁）：", result.stdout)
        self.assertRegex(result.stdout, r"派生值：HP \d+，MP \d+，SAN \d+，MOV [789]，伤害加值 ")

        data = json.loads(spec.read_text(encoding="utf-8"))
        for attribute in ("STR", "CON", "SIZ", "DEX", "APP", "INT", "POW", "EDU"):
            value = data["characteristics"][attribute]
            self.assertTrue(1 <= value <= 99, f"{attribute}={value}")
        self.assertTrue(15 <= data["luck"] <= 90 and data["luck"] % 5 == 0, data["luck"])
        self.assertLessEqual(data["characteristics"]["APP"], 70)

    def test_backstory_rolls_six_entries_into_spec(self):
        spec = self.root / "card.json"
        self.assertEqual(run("spec", "--out", str(spec), "--name", "试验").returncode, 0)

        all_entries = run("backstory", "--spec", str(spec))
        self.assertEqual(all_entries.returncode, 0, all_entries.stderr)
        lines = [line for line in all_entries.stdout.splitlines() if not line.startswith("已写入")]
        self.assertEqual(len(lines), 6)
        for index, label in enumerate(("形象描述", "思想/信念", "重要之人", "意义非凡之地", "宝贵之物", "特质")):
            self.assertTrue(lines[index].startswith(f"{label}："), lines[index])

        data = json.loads(spec.read_text(encoding="utf-8"))
        for key in ("appearance", "beliefs", "significantPerson", "location", "possession", "trait"):
            self.assertTrue(data["background"][key], f"background.{key} 没写进去")

        one = run("backstory", "--spec", str(spec), "--entry", "特质")
        self.assertEqual(one.returncode, 0, one.stderr)
        self.assertRegex(one.stdout, r"^特质：")

    # ------------------------------------------------------------ 写卡与校验

    def test_write_renders_card_and_check_passes(self):
        spec = self.write_spec(sample_spec())
        card = self.root / "cards" / "调查员_沈砚秋.md"
        write = run("write", "--spec", str(spec), "--out", str(card))
        self.assertEqual(write.returncode, 0, write.stdout + write.stderr)
        self.assertIn("派生值：HP 11，MP 10，SAN 50，MOV 8，伤害加值 0，体格 0，幸运 55", write.stdout)

        text = card.read_text(encoding="utf-8")
        self.assertRegex(text, r"(?m)^# 调查员：沈砚秋$")
        self.assertIn("| 合计 | 485 |", text)
        self.assertIn("- 关键背景连接 ★：重要之人", text)

        check = run("check", "--file", str(card))
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)
        self.assertIn("结论：通过", check.stdout)

    def test_occupation_formula_parses_dex_and_multiply_signs(self):
        # EDU 80、DEX 65：EDU*2+DEX*2 = 290 点；属性名里的 X 不能被当成乘号。
        spec = sample_spec()
        spec["occupationFormula"] = "EDU*2+DEX*2"
        values = {"图书馆使用": 55, "聆听": 45, "说服": 45}
        for skill in spec["skills"]:
            if skill["name"] in values:
                skill["value"] = values[skill["name"]]
        result = run("check", "--spec", str(self.write_spec(spec, "formula.json")))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("无法解析", result.stdout + result.stderr)
        self.assertIn("职业技能点还剩 30 点未分配", result.stdout)

        for formula in ("EDU*4", "EDU×4", "EDU X 4", "EDU*2 + DEX*2"):
            variant = sample_spec()
            variant["occupationFormula"] = formula
            output = run("check", "--spec", str(self.write_spec(variant, "variant.json")))
            self.assertNotIn("无法解析", output.stdout + output.stderr, formula)

    def test_bad_spec_is_rejected(self):
        spec = sample_spec()
        spec["skills"][1] = {"name": "格斗", "value": 80, "kind": "occupation"}
        result = run("check", "--spec", str(self.write_spec(spec, "bad.json")))
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("宽泛技能「格斗」", result.stdout)
        self.assertIn("超过上限 75", result.stdout)

        altered = copy.deepcopy(sample_spec())
        altered["derived"] = {"HP": 99}
        derived = run("check", "--spec", str(self.write_spec(altered, "derived.json")))
        self.assertEqual(derived.returncode, 1)
        self.assertIn("衍生值 HP 写成 99，按属性应为 11", derived.stdout)

    def test_hand_edited_card_is_caught(self):
        spec = self.write_spec(sample_spec())
        card = self.root / "cards" / "调查员_沈砚秋.md"
        self.assertEqual(run("write", "--spec", str(spec), "--out", str(card)).returncode, 0)

        card.write_text(card.read_text(encoding="utf-8").replace("| HP | 11 |", "| HP | 99 |"), encoding="utf-8")
        check = run("check", "--file", str(card))
        self.assertEqual(check.returncode, 1)
        self.assertIn("衍生值 HP 写成 99，按属性应为 11", check.stdout)

    def test_write_does_not_overwrite_and_bad_input_exits_2(self):
        spec = self.write_spec(sample_spec())
        card = self.root / "cards" / "调查员_沈砚秋.md"
        self.assertEqual(run("write", "--spec", str(spec), "--out", str(card)).returncode, 0)

        again = run("write", "--spec", str(spec), "--out", str(card))
        self.assertEqual(again.returncode, 2)
        self.assertIn("已存在", again.stderr)

        missing = run("check", "--file", str(self.root / "nope.md"))
        self.assertEqual(missing.returncode, 2)
        self.assertIn("不存在", missing.stderr)

        self.assertEqual(run("check").returncode, 2)

    def test_scenario_mode(self):
        card_dir = self.root / "失眠" / "03_角色卡"
        card_dir.mkdir(parents=True)

        empty = run("check", "--scenario", "失眠", "--root", str(self.root))
        self.assertEqual(empty.returncode, 1)
        self.assertIn("还没有角色卡", empty.stdout)

        spec = self.write_spec(sample_spec())
        written = run("write", "--spec", str(spec), "--scenario", "失眠", "--root", str(self.root))
        self.assertEqual(written.returncode, 0, written.stdout + written.stderr)
        self.assertTrue((card_dir / "调查员_沈砚秋.md").is_file())

        ok = run("check", "--scenario", "失眠", "--root", str(self.root))
        self.assertEqual(ok.returncode, 0, ok.stdout)


class TemplateTest(unittest.TestCase):
    def test_templates_live_in_the_skill_directory(self):
        self.assertEqual(inv.TEMPLATES_DIR, SKILL / "templates")
        self.assertTrue(inv.CARD_TEMPLATE.is_file())
        self.assertTrue(inv.SPEC_TEMPLATE.is_file())

    def test_card_template_carries_every_required_heading(self):
        headings = re.findall(r"(?m)^##\s+(.+?)\s*$", inv.load_template(inv.CARD_TEMPLATE))
        for heading in inv.REQUIRED_HEADINGS:
            self.assertIn(heading, headings, f"card.md 缺少「## {heading}」，渲染出的卡会被 check 判为缺段落")

    def test_spec_template_covers_attributes_and_background(self):
        skeleton = inv.spec_skeleton("npc", "试验")
        self.assertEqual(tuple(skeleton["characteristics"]), inv.ATTRS)
        self.assertEqual(tuple(skeleton["background"]), tuple(inv.BG_KEYS.values()))
        self.assertTrue(skeleton["_notes"])
        self.assertEqual(skeleton["kind"], "npc")
        self.assertEqual(skeleton["identity"]["name"], "试验")

    def test_rendered_card_leaves_no_placeholder(self):
        text = inv.render_card(sample_spec())
        self.assertIsNone(re.search(r"\{[A-Za-z_][A-Za-z0-9_]*\}", text), text)

    def test_card_layout_comes_from_the_template(self):
        custom = "# {kind}：{name}\n合计 {attributeTotal}\n"
        self.assertEqual(inv.render_card(sample_spec(), custom), "# 调查员：沈砚秋\n合计 485\n")

    def test_spec_skeleton_comes_from_the_template(self):
        custom = '{"kind": "{kind}", "identity": {"name": "{name}"}}'
        self.assertEqual(inv.spec_skeleton("investigator", "沈砚秋", custom), {"kind": "investigator", "identity": {"name": "沈砚秋"}})

    def test_name_is_json_escaped(self):
        self.assertEqual(inv.spec_skeleton("investigator", 'a"b')["identity"]["name"], 'a"b')

    def test_missing_template_is_a_spec_error(self):
        with self.assertRaises(inv.SpecError):
            inv.load_template(SKILL / "templates" / "不存在.md")

    def test_missing_placeholder_value_is_a_spec_error(self):
        with self.assertRaises(inv.SpecError):
            inv.fill_template("# {kind}：{unknown}\n", {"kind": "调查员"})

    def test_cli_reports_missing_template_dir(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "skill" / "scripts" / "investigator.py"
            script.parent.mkdir(parents=True)
            script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(script), "spec", "--out", str(Path(temp) / "s.json")],
                capture_output=True,
                text=True,
                encoding="utf-8",
                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            )
            self.assertEqual(result.returncode, 2, result.stdout)
            self.assertIn("模板文件不存在", result.stderr)

    def test_layout_is_not_embedded_in_the_script(self):
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("## 属性", source)
        self.assertNotIn("| 技能 | 数值 | 类别 |", source)
        self.assertNotIn("属性与幸运用 roll", source)
        self.assertNotIn("NOTES", source)


if __name__ == "__main__":
    unittest.main(verbosity=2)
