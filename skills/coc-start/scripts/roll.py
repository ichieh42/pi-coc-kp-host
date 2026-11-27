#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开团掷骰与技能检定脚本。

  python scripts/roll.py roll  <表达式>
  python scripts/roll.py check --value <技能值> [--label <名称>] [--difficulty regular|hard|extreme]
                              [--bonus 0-2] [--penalty 0-2]

骰子表达式、成功等级、难度缩放与奖励/惩罚骰都只在这里定义；技能正文只描述用法。
退出码：0 成功，2 参数错误。
"""

from __future__ import annotations

import argparse
import random
import re
import sys

RNG = random.SystemRandom()

EXPR_PATTERN = re.compile(r"^(?:(\d*)d(\d+))(?:([+-])(\d+))?$")


class UsageError(Exception):
    """参数或用法错误，退出码 2。"""


def roll_expr(expr: str) -> tuple[str, int]:
    """掷 NdS±M 表达式，返回（每颗骰子的明细，合计）。"""
    normalized = expr.strip().lower()
    if normalized.startswith("d"):
        normalized = "1" + normalized
    match = EXPR_PATTERN.match(normalized)
    if not match:
        raise UsageError("骰子表达式只支持 d100、1d6、2d6、1d4+2 这类写法")
    count = int(match.group(1) or "1")
    sides = int(match.group(2))
    sign = match.group(3)
    mod = int(match.group(4) or "0")
    if count < 1 or count > 100 or sides < 2 or sides > 1000:
        raise UsageError("骰子数量或面数超出范围（1-100 颗，2-1000 面）")

    rolls = [RNG.randint(1, sides) for _ in range(count)]
    total = sum(rolls)
    if sign == "+":
        total += mod
    if sign == "-":
        total -= mod

    detail = f"{count}d{sides}: " + ", ".join(str(value) for value in rolls)
    if sign:
        detail += f" {sign} {mod}"
    return detail, total


def effective_value(value: int, difficulty: str) -> int:
    if difficulty == "hard":
        return max(1, value // 2)
    if difficulty == "extreme":
        return max(1, value // 5)
    return value


def success_level(roll: int, value: int, target: int) -> str:
    """大失败线看技能原值，难度只缩放成功线，不改变技能本身的高低。"""
    if roll == 1:
        return "大成功"
    if roll == 100 or (value < 50 and roll >= 96):
        return "大失败"
    if roll > target:
        return "失败"
    if roll <= value // 5:
        return "极难成功"
    if roll <= value // 2:
        return "困难成功"
    return "常规成功"


def roll_d100(bonus: int, penalty: int) -> tuple[int, list[int]]:
    """共享个位骰，额外掷十位骰；奖励取最低，惩罚取最高，一颗对一颗相抵。"""
    net = bonus - penalty
    units = RNG.randint(0, 9)
    candidates: list[int] = []
    for _ in range(abs(net) + 1):
        value = RNG.randint(0, 9) * 10 + units
        candidates.append(100 if value == 0 else value)
    if net > 0:
        return min(candidates), candidates
    if net < 0:
        return max(candidates), candidates
    return candidates[0], candidates


def d100_text(roll: int, candidates: list[int], bonus: int, penalty: int) -> str:
    net = bonus - penalty
    if net == 0:
        note = "（奖励与惩罚相抵）" if bonus and penalty else ""
        return f"1D100 = {roll}{note}"
    label = "奖励骰" if net > 0 else "惩罚骰"
    pick = "取低" if net > 0 else "取高"
    shown = "、".join(str(value) for value in candidates)
    return f"1D100 = {roll}（{label} {abs(net)}：{shown} → {pick}）"


def cmd_roll(args: argparse.Namespace) -> int:
    detail, total = roll_expr(args.expr)
    print(f"{detail}; total = {total}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    target = effective_value(args.value, args.difficulty)
    roll, candidates = roll_d100(args.bonus, args.penalty)
    level = success_level(roll, args.value, target)
    label = args.label or "检定"
    suffix = f"（{args.difficulty}，目标 {target}）" if args.difficulty != "regular" else ""
    print(f"过【{label}】检定，数值 {args.value}{suffix}。{d100_text(roll, candidates, args.bonus, args.penalty)}。结果：{level}。")
    return 0


def skill_value(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError(f"技能值须为整数：{raw}") from None
    if not 1 <= value <= 100:
        raise argparse.ArgumentTypeError(f"技能值须在 1-100：{value}")
    return value


def dice_count(raw: str) -> int:
    try:
        count = int(raw)
    except ValueError:
        raise argparse.ArgumentTypeError(f"奖励/惩罚骰须为整数：{raw}") from None
    if not 0 <= count <= 2:
        raise argparse.ArgumentTypeError(f"奖励/惩罚骰须在 0-2：{count}")
    return count


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="roll.py",
        description="开团掷骰与技能检定",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    roll = sub.add_parser("roll", help="掷表达式骰")
    roll.add_argument("expr", help="骰子表达式，如 d100、1d6、2d6、1d4+2")

    check = sub.add_parser("check", help="技能或属性检定")
    check.add_argument("--value", type=skill_value, required=True, help="技能或属性值（1-100）")
    check.add_argument("--label", default="", help="技能或属性名")
    check.add_argument("--difficulty", choices=("regular", "hard", "extreme"), default="regular", help="检定难度")
    check.add_argument("--bonus", type=dice_count, default=0, help="奖励骰（0-2）")
    check.add_argument("--penalty", type=dice_count, default=0, help="惩罚骰（0-2）")

    usage_lines = "\n".join(child.format_usage().strip() for child in sub.choices.values())
    parser.epilog = f"子命令用法：\n{usage_lines}\n\n退出码：0 成功，2 参数错误。"
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    args = parse_args(argv)
    try:
        if args.command == "roll":
            return cmd_roll(args)
        if args.command == "check":
            return cmd_check(args)
        raise UsageError(f"未知子命令：{args.command}")
    except UsageError as error:
        sys.stderr.write(f"{error}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
