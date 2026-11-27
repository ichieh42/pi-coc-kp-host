#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""调查员卡（车卡）的生成、掷骰与校验脚本。

  python skills/coc-investigator/scripts/investigator.py spec      --out card.json [--kind investigator|npc] [--name 姓名]
  python skills/coc-investigator/scripts/investigator.py roll      [--spec card.json] [--age 32]
  python skills/coc-investigator/scripts/investigator.py backstory [--spec card.json] [--entry 特质]
  python skills/coc-investigator/scripts/investigator.py derived   --str 50 --con 55 --siz 60 --dex 65 --pow 50
  python skills/coc-investigator/scripts/investigator.py write     --spec card.json --scenario 失眠 [--root KP_host] [--force]
  python skills/coc-investigator/scripts/investigator.py write     --spec card.json --out 03_角色卡/调查员_x.md [--force]
  python skills/coc-investigator/scripts/investigator.py check     --spec card.json
  python skills/coc-investigator/scripts/investigator.py check     --file 03_角色卡/调查员_x.md
  python skills/coc-investigator/scripts/investigator.py check     --scenario 失眠 [--root KP_host]

卡片与 spec 骨架的模板正文在技能的 templates/ 目录（card.md / spec.json，占位符用 {名称} 替换）；
掷骰表、字段校验、技能点数、派生值与年龄调整只在这里定义；技能正文只描述规则。
退出码：0 通过，1 校验失败，2 参数、文件或 spec 结构错误。
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

CARDS_DIR = "03_角色卡"

# 模板目录：card.md 是角色卡正文，spec.json 是 spec 骨架；{名称} 形式的占位符在渲染时替换。
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
CARD_TEMPLATE = TEMPLATES_DIR / "card.md"
SPEC_TEMPLATE = TEMPLATES_DIR / "spec.json"

ATTRS = ("STR", "CON", "SIZ", "DEX", "APP", "INT", "POW", "EDU")

IDENTITY_FIELDS = (
    ("性别", "gender"),
    ("年龄", "age"),
    ("职业", "occupation"),
    ("教育", "education"),
    ("住地", "residence"),
    ("故乡", "hometown"),
    ("当前时间", "currentTime"),
)

BG_LABELS = ("外貌", "思想/信念", "重要之人", "意义非凡之地", "宝贵之物", "特质")

BG_KEYS = {
    "外貌": "appearance",
    "思想/信念": "beliefs",
    "重要之人": "significantPerson",
    "意义非凡之地": "location",
    "宝贵之物": "possession",
    "特质": "trait",
}

SKILL_KINDS = {
    "occupation": "职业",
    "interest": "兴趣",
    "native": "母语",
    "base": "基础",
}

KIND_BY_LABEL = {label: key for key, label in SKILL_KINDS.items()}

BROAD_SKILLS = ("格斗", "射击", "艺术与手艺", "科学", "生存", "驾驶")

REQUIRED_HEADINGS = ("外貌", "简短背景故事", "属性", "技能", "随身物品", "背景条目")

BACKSTORY_TABLES: dict[str, tuple[str, ...]] = {
    "形象描述": (
        "结实的", "英俊的", "笨拙的", "机灵的", "迷人的", "聪明的", "邋遢的", "肮脏的", "耀眼的",
        "年轻的", "疲倦脸", "啤酒肚", "长头发", "优雅的", "稀烂的", "苍白的", "阴沉的", "乐观的",
        "棕褐色的", "古板的", "狐臭的", "健壮的", "娇俏的", "魁梧的", "迟钝的", "娃娃脸", "死人脸",
        "书呆子", "肥胖的", "苗条的", "矮壮的", "平庸的", "皱纹人", "狡猾的", "筋肉人", "虚弱的",
    ),
    "思想/信念": (
        "你信仰并祈拜一位大能", "人类无需上帝", "科学万能，科学万岁", "命中注定",
        "你是社团或秘密结社的一员", "社会坏掉了，而你将成为正义的伙伴", "神秘依然在",
        "诸君，我喜欢政治", "金钱就是力量，你将竭尽全力获取能看到的一切", "竞选者/激进主义者",
    ),
    "重要之人": (
        "父辈", "祖父辈", "兄弟", "孩子", "另一半", "指引你人生技能的人", "青梅竹马",
        "名人、偶像或英雄", "同团的另一位调查员", "游戏中另一位 NPC",
    ),
    "意义非凡之地": (
        "你最爱的学府", "你的故乡", "相识初恋之处", "静思之地", "社交之地",
        "联系你思想/信念的场所", "重要之人的坟墓", "家族所在", "生命中最高兴时的所在", "工作地点",
    ),
    "宝贵之物": (
        "与你得意技相关之物", "职业必需品", "童年的遗留物", "逝者遗物", "重要之人给予之物",
        "收藏品", "你发掘而不知真相的东西", "体育用品", "武器", "宠物",
    ),
    "特质": (
        "慷慨大方", "善待动物", "梦想家", "享乐主义者", "赌徒、冒险家", "好厨子、好吃货",
        "女人缘/万人迷", "忠心在我", "好名头", "雄心壮志",
    ),
}

TABLE_TO_BG = {
    "形象描述": "appearance",
    "思想/信念": "beliefs",
    "重要之人": "significantPerson",
    "意义非凡之地": "location",
    "宝贵之物": "possession",
    "特质": "trait",
}

RNG = random.SystemRandom()

# 年龄档：(上限, 受罚属性组, 组内合计扣点, APP 扣点, EDU 强化检定次数)
AGE_RULES = (
    (19, ("STR", "SIZ"), 5, 0, 0),
    (39, (), 0, 0, 1),
    (49, ("STR", "CON", "DEX"), 5, 5, 2),
    (59, ("STR", "CON", "DEX"), 10, 10, 3),
    (69, ("STR", "CON", "DEX"), 20, 15, 4),
    (79, ("STR", "CON", "DEX"), 40, 20, 4),
    (89, ("STR", "CON", "DEX"), 80, 25, 4),
)

class SpecError(Exception):
    """spec 结构或参数层面的错误，对应退出码 2。"""


# ---------------------------------------------------------------- 规则内核


def move_rate(str_: int, dex: int, siz: int) -> int:
    if str_ > siz and dex > siz:
        return 9
    if str_ < siz and dex < siz:
        return 7
    return 8


def damage_bonus(str_plus_siz: int) -> tuple[str, int]:
    if str_plus_siz < 65:
        return "-2", -2
    if str_plus_siz < 85:
        return "-1", -1
    if str_plus_siz < 125:
        return "0", 0
    if str_plus_siz < 165:
        return "+1D4", 1
    if str_plus_siz < 205:
        return "+1D6", 2
    extra = (str_plus_siz - 205) // 80
    return f"+{2 + extra}D6", 3 + extra


def derived_values(chars: dict[str, int]) -> dict[str, object]:
    bonus, build = damage_bonus(chars["STR"] + chars["SIZ"])
    return {
        "HP": (chars["CON"] + chars["SIZ"]) // 10,
        "MP": chars["POW"] // 5,
        "SAN": chars["POW"],
        "MOV": move_rate(chars["STR"], chars["DEX"], chars["SIZ"]),
        "伤害加值": bonus,
        "体格": build,
    }


def age_note(age: int) -> str:
    """年龄调整是掷骰后的机械步骤，脚本无法反推，只能提示该做什么。"""
    if age <= 19:
        return "15-19：STR+SIZ 合计 −5，EDU −5"
    if age <= 39:
        return "20-39：一次 EDU 强化检定（1D100 > EDU 时 EDU +1D10，上限 99）"
    if age <= 49:
        return "40-49：STR+CON+DEX 合计 −5，APP −5，两次 EDU 强化检定"
    if age <= 59:
        return "50-59：STR+CON+DEX 合计 −10，APP −10，三次 EDU 强化检定"
    if age <= 69:
        return "60-69：STR+CON+DEX 合计 −20，APP −15，四次 EDU 强化检定"
    if age <= 79:
        return "70-79：STR+CON+DEX 合计 −40，APP −20，四次 EDU 强化检定"
    return "80-89：STR+CON+DEX 合计 −80，APP −25，四次 EDU 强化检定"


def formula_points(formula: object, chars: dict[str, int]) -> int | None:
    """职业点数公式：若干 ATTR*N 项相加，例如 EDU*4 或 EDU*2+STR*2+DEX*2。"""
    # 只把「字母后、数字前」的乘号写法归一成 *：属性名本身含 X（DEX），全局替换会把 DEX*2 拆坏。
    text = re.sub(r"(?<=[A-Za-z])\s*[xX×]\s*(?=\d)", "*", str(formula or "")).replace(" ", "")
    if not text:
        return None
    total = 0
    for term in text.split("+"):
        attr, sep, mult = term.partition("*")
        attr = attr.upper()
        if not sep or attr not in ATTRS or not mult.isdigit():
            raise SpecError(f"occupationFormula 无法解析：{formula}（写成 ATTR*N 相加，如 EDU*4）")
        total += chars[attr] * int(mult)
    return total


# ---------------------------------------------------------------- 掷骰


def die(sides: int) -> int:
    return RNG.randint(1, sides)


def _spread(chars: dict[str, int], group: tuple[str, ...], total: int) -> int:
    """把组内合计扣点轮流摊到属性上，最低到 1；返回没扣完的余量。"""
    remaining = total
    index = 0
    while remaining > 0 and group:
        if all(chars[attr] <= 1 for attr in group):
            break
        attr = group[index % len(group)]
        if chars[attr] > 1:
            chars[attr] -= 1
            remaining -= 1
        index += 1
    return remaining


def apply_age(chars: dict[str, int], age: int) -> list[str]:
    """按年龄调整属性，返回每一步的说明。"""
    rule = next((item for item in AGE_RULES if age <= item[0]), AGE_RULES[-1])
    _limit, group, penalty, app_penalty, edu_checks = rule
    lines: list[str] = []

    if age <= 19:
        before = chars["EDU"]
        chars["EDU"] = max(1, before - 5)
        lines.append(f"15-19 岁：EDU {before} → {chars['EDU']}")

    if penalty and group:
        before = {attr: chars[attr] for attr in group}
        leftover = _spread(chars, group, penalty)
        changed = "、".join(f"{attr} {before[attr]}→{chars[attr]}" for attr in group if chars[attr] != before[attr])
        lines.append(f"{age} 岁：{'/'.join(group)} 合计 −{penalty}（{changed}）")
        if leftover:
            lines.append(f"  还有 {leftover} 点扣不下去，属性已经到 1，请手动确认")

    if app_penalty:
        before = chars["APP"]
        chars["APP"] = max(1, before - app_penalty)
        lines.append(f"APP {before} → {chars['APP']}")

    for _ in range(edu_checks):
        roll = die(100)
        if roll > chars["EDU"]:
            gain = die(10)
            before = chars["EDU"]
            chars["EDU"] = min(99, before + gain)
            lines.append(f"EDU 强化检定 1D100 = {roll} > {before}，EDU +{gain} → {chars['EDU']}")
        else:
            lines.append(f"EDU 强化检定 1D100 = {roll} ≤ {chars['EDU']}，不提升")

    return lines


CHARACTERISTIC_DICE = {
    "STR": (3, 6, 0),
    "CON": (3, 6, 0),
    "SIZ": (2, 6, 6),
    "DEX": (3, 6, 0),
    "APP": (3, 6, 0),
    "INT": (2, 6, 6),
    "POW": (3, 6, 0),
    "EDU": (2, 6, 6),
}


def roll_characteristics() -> tuple[dict[str, int], int, list[str]]:
    chars: dict[str, int] = {}
    lines: list[str] = []
    for attr, (count, sides, mod) in CHARACTERISTIC_DICE.items():
        rolls = [die(sides) for _ in range(count)]
        chars[attr] = (sum(rolls) + mod) * 5
        formula = f"{count}D{sides}" + (f"+{mod}" if mod else "")
        lines.append(f"{attr} {chars[attr]}（{formula} = {sum(rolls) + mod}）")
    luck_rolls = [die(6) for _ in range(3)]
    luck = sum(luck_rolls) * 5
    lines.append(f"幸运 {luck}（3D6 = {sum(luck_rolls)}）")
    return chars, luck, lines


def derived_summary(chars: dict[str, int]) -> str:
    values = derived_values(chars)
    return "，".join(f"{key} {value}" for key, value in values.items())


# ---------------------------------------------------------------- 校验


def _error(items: list[tuple[str, str]], message: str) -> None:
    items.append(("error", message))


def _warn(items: list[tuple[str, str]], message: str) -> None:
    items.append(("warn", message))


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def validate_spec(
    spec: dict,
    occupation_cap: int = 75,
    interest_cap: int = 60,
    formula_required: bool = True,
) -> list[tuple[str, str]]:
    items: list[tuple[str, str]] = []

    kind = spec.get("kind")
    if kind not in ("investigator", "npc"):
        _error(items, "kind 必须是 investigator 或 npc")

    identity = spec.get("identity") or {}
    if not isinstance(identity, dict):
        _error(items, "identity 必须是对象")
        identity = {}

    age = 0
    for label, key in IDENTITY_FIELDS:
        value = identity.get(key)
        if key == "age":
            try:
                age = int(value)  # type: ignore[arg-type]
            except (TypeError, ValueError):
                _error(items, "身份缺少可解析的「年龄」")
                continue
            if not 15 <= age <= 89:
                _error(items, f"年龄超出 15-89：{age}")
            continue
        if not _text(value):
            _error(items, f"身份缺少「{label}」")
    name = _text(identity.get("name"))
    if not name:
        _error(items, "身份缺少「姓名」")
    elif re.search(r'[\\/:*?"<>|]', name):
        _error(items, f"姓名不能含路径分隔符或非法字符：{name}")

    chars: dict[str, int] = {}
    raw_chars = spec.get("characteristics") or {}
    if not isinstance(raw_chars, dict):
        _error(items, "characteristics 必须是对象")
        raw_chars = {}
    for attr in ATTRS:
        value = raw_chars.get(attr)
        if isinstance(value, bool) or not isinstance(value, int):
            _error(items, f"属性 {attr} 必须是整数")
            continue
        if not 1 <= value <= 99:
            _error(items, f"属性 {attr} 超出 1-99：{value}")
            continue
        chars[attr] = value

    luck = spec.get("luck")
    if isinstance(luck, bool) or not isinstance(luck, int) or not 1 <= luck <= 99:
        _error(items, "幸运必须是 1-99 的整数")

    credit = spec.get("creditRating") or {}
    if not isinstance(credit, dict):
        _error(items, "creditRating 必须是对象")
        credit = {}
    credit_value = credit.get("value")
    if isinstance(credit_value, bool) or not isinstance(credit_value, int) or not 0 <= credit_value <= 99:
        _error(items, "信用评级必须是 0-99 的整数")
    if not _text(credit.get("lifestyle")):
        _error(items, "缺少信用评级对应的生活方式描述")

    skills = spec.get("skills")
    if not isinstance(skills, list):
        _error(items, "skills 必须是数组")
        skills = []
    if not 10 <= len(skills) <= 14:
        _error(items, f"技能应为 10-14 项，现在是 {len(skills)} 项")

    occupation_spent = 0
    interest_spent = 0
    credit_skill: int | None = None

    for index, raw in enumerate(skills, start=1):
        if not isinstance(raw, dict):
            _error(items, f"第 {index} 项技能必须是对象")
            continue
        skill_name = _text(raw.get("name"))
        if not skill_name:
            _error(items, f"第 {index} 项技能缺少名称")
            continue
        skill_kind = raw.get("kind")
        if skill_kind not in SKILL_KINDS:
            _error(items, f"技能「{skill_name}」的 kind 必须是 occupation/interest/native/base")
            continue
        value = raw.get("value")
        if isinstance(value, bool) or not isinstance(value, int):
            _error(items, f"技能「{skill_name}」的数值必须是整数")
            continue
        if not 0 <= value <= 99:
            _error(items, f"技能「{skill_name}」超出 0-99：{value}")
            continue
        if skill_name in BROAD_SKILLS:
            _error(items, f"宽泛技能「{skill_name}」必须写具体专项，如 {skill_name}（具体专项）")
        if skill_name == "信用评级":
            credit_skill = value
        if skill_kind == "native":
            if "EDU" in chars and value < chars["EDU"]:
                _error(items, f"母语数值 {value} 低于 EDU {chars['EDU']}")
            continue
        if skill_kind in ("occupation", "interest"):
            base = raw.get("base", 0)
            if isinstance(base, bool) or not isinstance(base, int) or base < 0:
                _error(items, f"技能「{skill_name}」的 base 必须是非负整数")
                continue
            spent = value - base
            if spent < 0:
                _error(items, f"技能「{skill_name}」低于基础值 {base}，分配点数为负")
                continue
            if skill_kind == "occupation":
                if value > occupation_cap:
                    _error(items, f"职业技能「{skill_name}」{value} 超过上限 {occupation_cap}")
                occupation_spent += spent
            else:
                if value > interest_cap:
                    _error(items, f"兴趣技能「{skill_name}」{value} 超过上限 {interest_cap}")
                interest_spent += spent

    if credit_skill is None:
        _error(items, "技能表里缺少「信用评级」（信用评级是一项技能）")
    elif isinstance(credit_value, int) and not isinstance(credit_value, bool) and credit_skill != credit_value:
        _error(items, f"信用评级技能值 {credit_skill} 与头部信用评级 {credit_value} 不一致")

    if len(chars) == len(ATTRS):
        computed = derived_values(chars)
        given = spec.get("derived")
        if isinstance(given, dict):
            for key, expected in computed.items():
                if key in given and _text(given[key]) != _text(expected):
                    _error(items, f"衍生值 {key} 写成 {_text(given[key])}，按属性应为 {_text(expected)}")
        elif given is not None:
            _error(items, "derived 必须是对象，留空由脚本计算")

        allowance = formula_points(spec.get("occupationFormula"), chars)
        if allowance is None:
            if formula_required:
                _warn(items, "没有 occupationFormula，跳过职业技能点核算")
        elif occupation_spent > allowance:
            _error(items, f"职业技能点超支：用了 {occupation_spent}，上限 {allowance}")
        elif occupation_spent < allowance:
            _warn(items, f"职业技能点还剩 {allowance - occupation_spent} 点未分配（作废）")

        if formula_required or allowance is not None:
            interest_allowance = chars["INT"] * 2
            if interest_spent > interest_allowance:
                _error(items, f"兴趣技能点超支：用了 {interest_spent}，上限 {interest_allowance}")
            elif interest_spent < interest_allowance:
                _warn(items, f"兴趣技能点还剩 {interest_allowance - interest_spent} 点未分配（作废）")

    background = spec.get("background") or {}
    if not isinstance(background, dict):
        _error(items, "background 必须是对象")
        background = {}
    for label, key in BG_KEYS.items():
        if not _text(background.get(key)):
            _error(items, f"背景条目缺少「{label}」")

    key_connection = spec.get("keyConnection")
    normalized = BG_KEYS.get(_text(key_connection), _text(key_connection))
    if normalized not in BG_KEYS.values():
        _error(items, "keyConnection 必须是六项背景条目之一（关键背景连接 ★ 恰好一项）")

    if len(_text(spec.get("appearance"))) < 10:
        _warn(items, "外貌描述太短，写一句玩家能记住的第一印象")
    if len(_text(spec.get("backstory"))) < 20:
        _warn(items, "背景故事太短，补上成长经历与入场动机")

    belongings = spec.get("belongings")
    if not isinstance(belongings, list) or not [item for item in belongings if _text(item)]:
        _error(items, "随身物品至少写一项")

    if age:
        _warn(items, f"确认已应用年龄调整：{age_note(age)}")

    return items


# ---------------------------------------------------------------- 模板与渲染


PLACEHOLDER = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def load_template(path: Path) -> str:
    if not path.is_file():
        raise SpecError(f"模板文件不存在：{path}")
    return path.read_text(encoding="utf-8")


def fill_template(body: str, values: dict[str, str]) -> str:
    """把模板里的 {名称} 换成 values 的取值；模板要的键没给就报错。"""
    missing = sorted(set(PLACEHOLDER.findall(body)) - set(values))
    if missing:
        raise SpecError(f"模板缺少取值：{'、'.join(missing)}")
    for key, value in values.items():
        body = body.replace("{" + key + "}", value)
    return body


def render_card(spec: dict, template: str | None = None) -> str:
    kind = "调查员" if spec.get("kind") == "investigator" else "NPC 队友"
    identity = spec["identity"]
    chars = spec["characteristics"]
    credit = spec["creditRating"]
    derived = derived_values(chars)
    key_key = BG_KEYS.get(_text(spec["keyConnection"]), _text(spec["keyConnection"]))
    key_label = next(label for label, key in BG_KEYS.items() if key == key_key)

    values = {key: _text(identity[key]) for _label, key in IDENTITY_FIELDS}
    values.update(
        {
            "kind": kind,
            "name": _text(identity["name"]),
            "creditRating": _text(credit["value"]),
            "lifestyle": _text(credit["lifestyle"]),
            "appearance": _text(spec["appearance"]),
            "backstory": _text(spec["backstory"]),
            "attributeTotal": str(sum(chars[attr] for attr in ATTRS)),
            "attributeRows": "\n".join(f"| {attr} | {chars[attr]} |" for attr in ATTRS),
            "derivedRows": "\n".join(
                f"| {label} | {value} |"
                for label, value in (
                    ("HP", derived["HP"]),
                    ("MP", derived["MP"]),
                    ("SAN", derived["SAN"]),
                    ("幸运", spec["luck"]),
                    ("MOV", derived["MOV"]),
                    ("伤害加值", derived["伤害加值"]),
                    ("体格", derived["体格"]),
                )
            ),
            "skillRows": "\n".join(
                f"| {_text(skill['name'])} | {skill['value']} | {SKILL_KINDS[skill['kind']]} |"
                for skill in spec["skills"]
            ),
            "belongings": "\n".join(f"- {text}" for text in map(_text, spec["belongings"]) if text),
            "backgroundRows": "\n".join(
                [f"- {label}：{_text(spec['background'][key])}" for label, key in BG_KEYS.items()]
                + [f"- 关键背景连接 ★：{key_label}"]
            ),
        }
    )
    return fill_template(template if template is not None else load_template(CARD_TEMPLATE), values)


# ---------------------------------------------------------------- 解析已落盘的卡


def _split_sections(text: str) -> tuple[list[str], dict[str, list[str]]]:
    preamble: list[str] = []
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            current = heading.group(1)
            sections[current] = []
            continue
        if current is None:
            preamble.append(line)
        else:
            sections[current].append(line)
    return preamble, sections


def _table_rows(block: list[str]) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in block:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
            continue
        rows.append(cells)
    return rows


def _int_of(value: object) -> int | None:
    text = _text(value)
    return int(text) if re.fullmatch(r"-?\d+", text) else None


def parse_card(text: str) -> tuple[dict, list[tuple[str, str]]]:
    items: list[tuple[str, str]] = []
    preamble, sections = _split_sections(text)
    title = next((line for line in preamble if line.startswith("# ")), "")
    if title.startswith("# 调查员："):
        kind = "investigator"
    elif title.startswith("# NPC 队友："):
        kind = "npc"
    else:
        kind = ""
        _error(items, "标题应为「# 调查员：姓名」或「# NPC 队友：姓名」")

    for heading in REQUIRED_HEADINGS:
        if heading not in sections:
            _error(items, f"缺少「## {heading}」段落")

    identity: dict[str, object] = {}
    credit: dict[str, object] = {}
    if "：" in title:
        identity["name"] = title.split("：", 1)[1].strip()
    for line in preamble:
        match = re.match(r"^(性别|年龄|职业|教育|住地|故乡|当前时间|信用评级)：(.*)$", line.strip())
        if not match:
            continue
        label, value = match.group(1), match.group(2).strip()
        if label == "信用评级":
            number, _sep, lifestyle = value.partition("，")
            credit = {"value": _int_of(number), "lifestyle": lifestyle.strip()}
            continue
        key = next((key for name, key in IDENTITY_FIELDS if name == label), None)
        if key is None:
            continue
        identity[key] = _int_of(value) if key == "age" else value
    if not credit:
        _error(items, "头部缺少「信用评级：数值，生活方式」")

    chars: dict[str, int] = {}
    total: int | None = None
    derived: dict[str, object] = {}
    luck: int | None = None
    for cells in _table_rows(sections.get("属性", [])):
        if len(cells) < 2:
            continue
        label, number = cells[0], _int_of(cells[1])
        if label in ATTRS and number is not None:
            chars[label] = number
        elif label == "合计" and number is not None:
            total = number
        elif label == "幸运" and number is not None:
            luck = number
        elif label == "伤害加值":
            derived[label] = cells[1]
        elif label in ("HP", "MP", "SAN", "MOV", "体格") and number is not None:
            derived[label] = number
    for attr in ATTRS:
        if attr not in chars:
            _error(items, f"属性表缺少 {attr}")
    if total is None:
        _error(items, "属性表缺少「合计」行")
    elif len(chars) == len(ATTRS) and total != sum(chars.values()):
        _error(items, f"属性合计 {total} 与八项之和 {sum(chars.values())} 不一致")

    for label in ("HP", "MP", "SAN", "MOV", "伤害加值", "体格"):
        if label not in derived:
            _error(items, f"属性表缺少衍生值 {label}")
    if luck is None:
        _error(items, "属性表缺少「幸运」")

    skills: list[dict] = []
    for cells in _table_rows(sections.get("技能", [])):
        if len(cells) < 3 or cells[0] == "技能":
            continue
        skill_kind = KIND_BY_LABEL.get(cells[2])
        if skill_kind is None:
            _error(items, f"技能「{cells[0]}」的类别「{cells[2]}」不认识（应为职业/兴趣/母语/基础）")
            continue
        value = _int_of(cells[1])
        if value is None:
            _error(items, f"技能「{cells[0]}」的数值不是整数")
            continue
        skills.append({"name": cells[0], "value": value, "kind": skill_kind})

    background: dict[str, str] = {}
    key_connection = ""
    for line in sections.get("背景条目", []):
        stripped = line.strip()
        star = re.match(r"^-\s*关键背景连接\s*★\s*：(.*)$", stripped)
        if star:
            label = star.group(1).strip()
            key_connection = BG_KEYS.get(label, label)
            continue
        entry = re.match(r"^-\s*(外貌|思想/信念|重要之人|意义非凡之地|宝贵之物|特质)：(.*)$", stripped)
        if entry:
            background[BG_KEYS[entry.group(1)]] = entry.group(2).strip()
    if not key_connection:
        _error(items, "背景条目缺少「- 关键背景连接 ★：某项」")

    belonging_lines = [
        line.strip()[1:].strip()
        for line in sections.get("随身物品", [])
        if line.strip().startswith("- ") and len(line.strip()) > 2
    ]

    spec = {
        "kind": kind,
        "identity": identity,
        "creditRating": credit,
        "characteristics": chars,
        "luck": luck,
        "skills": skills,
        "appearance": "\n".join(line for line in sections.get("外貌", []) if line.strip()).strip(),
        "backstory": "\n".join(line for line in sections.get("简短背景故事", []) if line.strip()).strip(),
        "belongings": belonging_lines,
        "background": background,
        "keyConnection": key_connection,
        "derived": derived,
    }
    return spec, items


# ---------------------------------------------------------------- spec 骨架


def spec_skeleton(kind: str, name: str, template: str | None = None) -> dict:
    body = template if template is not None else load_template(SPEC_TEMPLATE)
    escaped = json.dumps(name, ensure_ascii=False)[1:-1]
    try:
        return json.loads(fill_template(body, {"kind": kind, "name": escaped}))
    except json.JSONDecodeError as error:
        raise SpecError(f"spec 模板不是合法 JSON：{error}") from error


# ---------------------------------------------------------------- 报告


def report(title: str, items: list[tuple[str, str]]) -> tuple[str, bool]:
    errors = [message for level, message in items if level == "error"]
    warns = [message for level, message in items if level == "warn"]
    lines = [title]
    for level, message in items:
        lines.append(f"  [{'错误' if level == 'error' else '警告'}] {message}")
    if not items:
        lines.append("  [通过] 字段、点数与派生值都对得上")
    lines.append(
        f"结论：通过（{len(warns)} 条警告）"
        if not errors
        else f"结论：{len(errors)} 项错误，{len(warns)} 条警告，先修错误"
    )
    return "\n".join(lines), bool(errors)


def card_path(root: str, scenario: str, name: str, kind: str) -> Path:
    clean = scenario.strip()
    if not clean or clean in (".", "..") or re.search(r'[\\/:*?"<>|]', clean):
        raise SpecError(f"战役名不能包含路径分隔符或非法字符：{scenario}")
    prefix = "调查员" if kind == "investigator" else "NPC队友"
    return Path(root).resolve() / clean / CARDS_DIR / f"{prefix}_{name}.md"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="investigator.py",
        description="CoC 7e 调查员卡：掷骰、生成 spec、写卡、校验卡。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    spec_cmd = sub.add_parser("spec", help="输出 spec 骨架 JSON")
    spec_cmd.add_argument("--out", required=True, help="骨架写到哪里")
    spec_cmd.add_argument("--kind", choices=["investigator", "npc"], default="investigator")
    spec_cmd.add_argument("--name", default="")
    spec_cmd.add_argument("--force", action="store_true")

    roll_cmd = sub.add_parser("roll", help="掷八项属性与幸运，可按年龄调整，并写回 spec")
    roll_cmd.add_argument("--spec", help="要把结果写进去的 spec")
    roll_cmd.add_argument("--age", type=int, help="年龄；省略时用 spec 里的 identity.age")

    backstory_cmd = sub.add_parser("backstory", help="随机背景条目，可写回 spec")
    backstory_cmd.add_argument("--spec", help="要把结果写进去的 spec")
    backstory_cmd.add_argument("--entry", choices=list(BACKSTORY_TABLES), help="只掷一项；省略则掷全部六项")

    derived_cmd = sub.add_parser("derived", help="按属性算 HP/MP/SAN/MOV/伤害加值/体格")
    derived_cmd.add_argument("--str", dest="str_", type=int, required=True)
    derived_cmd.add_argument("--con", type=int, required=True)
    derived_cmd.add_argument("--siz", type=int, required=True)
    derived_cmd.add_argument("--dex", type=int, required=True)
    derived_cmd.add_argument("--pow", type=int, required=True)

    write_cmd = sub.add_parser("write", help="校验 spec 并渲染成角色卡 .md")
    write_cmd.add_argument("--spec", required=True)
    write_cmd.add_argument("--scenario", help="战役名，落到 <root>/<战役名>/03_角色卡/")
    write_cmd.add_argument("--root", default="KP_host")
    write_cmd.add_argument("--out", help="直接指定卡片路径，与 --scenario 二选一")
    write_cmd.add_argument("--force", action="store_true")
    write_cmd.add_argument("--occupation-cap", type=int, default=75)
    write_cmd.add_argument("--interest-cap", type=int, default=60)

    check_cmd = sub.add_parser("check", help="校验 spec 或已落盘的卡")
    group = check_cmd.add_mutually_exclusive_group(required=True)
    group.add_argument("--spec")
    group.add_argument("--file")
    group.add_argument("--scenario")
    check_cmd.add_argument("--root", default="KP_host")
    check_cmd.add_argument("--occupation-cap", type=int, default=75)
    check_cmd.add_argument("--interest-cap", type=int, default=60)

    usage_lines = "\n".join(child.format_usage().strip() for child in sub.choices.values())
    parser.epilog = (
        f"子命令用法：\n{usage_lines}\n\n"
        "退出码：0 通过，1 校验失败，2 参数、文件或 spec 结构错误。"
    )
    return parser.parse_args(argv)


def load_spec(path: str) -> dict:
    file = Path(path)
    if not file.is_file():
        raise SpecError(f"spec 文件不存在：{path}")
    try:
        data = json.loads(file.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as error:
        raise SpecError(f"spec 不是合法 JSON：{error}") from error
    if not isinstance(data, dict):
        raise SpecError("spec 顶层必须是 JSON 对象")
    return data


def save_spec(path: str, spec: dict) -> None:
    Path(path).write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def cmd_derived(args: argparse.Namespace) -> int:
    chars = {"STR": args.str_, "CON": args.con, "SIZ": args.siz, "DEX": args.dex, "POW": args.pow}
    for attr, value in chars.items():
        if not 1 <= value <= 999:
            raise SpecError(f"属性 {attr} 超出 1-999：{value}")
    print(f"派生值：{derived_summary(chars)}")
    return 0


def cmd_roll(args: argparse.Namespace) -> int:
    spec = load_spec(args.spec) if args.spec else None
    age = args.age
    if age is None:
        identity_age = (spec or {}).get("identity", {}).get("age") if spec else None
        age = identity_age if isinstance(identity_age, int) and 15 <= identity_age <= 89 else 0

    chars, luck, lines = roll_characteristics()
    print("掷骰：" + "；".join(lines))
    if age:
        adjustments = apply_age(chars, age)
        print(f"年龄调整（{age} 岁）：" + ("；".join(adjustments) if adjustments else "无"))
    print("属性：" + "，".join(f"{attr} {chars[attr]}" for attr in ATTRS) + f"，幸运 {luck}")
    print(f"派生值：{derived_summary(chars)}")

    if spec is not None:
        spec["characteristics"] = chars
        spec["luck"] = luck
        save_spec(args.spec, spec)
        print(f"已写入 spec：{args.spec}")
    return 0


def cmd_backstory(args: argparse.Namespace) -> int:
    labels = [args.entry] if args.entry else list(BACKSTORY_TABLES)
    picked = {label: RNG.choice(BACKSTORY_TABLES[label]) for label in labels}
    for label, value in picked.items():
        print(f"{label}：{value}")

    if args.spec:
        spec = load_spec(args.spec)
        background = spec.get("background")
        if not isinstance(background, dict):
            background = {}
        for label, value in picked.items():
            background[TABLE_TO_BG[label]] = value
        spec["background"] = background
        save_spec(args.spec, spec)
        print(f"已写入 spec：{args.spec}")
    return 0


def cmd_spec(args: argparse.Namespace) -> int:
    out = Path(args.out)
    if out.exists() and not args.force:
        raise SpecError(f"{out} 已存在，加 --force 覆盖")
    out.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(spec_skeleton(args.kind, args.name), ensure_ascii=False, indent=2)
    out.write_text(body + "\n", encoding="utf-8", newline="\n")
    print(f"已生成 spec 骨架：{out}")
    print("填好后 write --spec，再 check 复验；派生值留空由脚本计算。")
    return 0


def cmd_write(args: argparse.Namespace) -> int:
    spec = load_spec(args.spec)
    items = validate_spec(spec, args.occupation_cap, args.interest_cap)
    text, failed = report(f"写卡前校验：{args.spec}", items)
    print(text)
    if failed:
        return 1

    if bool(args.scenario) == bool(args.out):
        raise SpecError("--scenario 与 --out 必须二选一")
    name = _text(spec["identity"]["name"])
    target = Path(args.out) if args.out else card_path(args.root, args.scenario, name, spec["kind"])
    if target.exists() and not args.force:
        raise SpecError(f"{target} 已存在，确认要覆盖就加 --force")

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_card(spec), encoding="utf-8", newline="\n")

    derived = derived_values(spec["characteristics"])
    print(f"已写入：{target}")
    print(
        "派生值："
        + "，".join(f"{key} {value}" for key, value in derived.items())
        + f"，幸运 {spec['luck']}"
    )
    occupation_spent = sum(
        skill["value"] - int(skill.get("base", 0)) for skill in spec["skills"] if skill["kind"] == "occupation"
    )
    interest_spent = sum(
        skill["value"] - int(skill.get("base", 0)) for skill in spec["skills"] if skill["kind"] == "interest"
    )
    occupation_allowance = formula_points(spec.get("occupationFormula"), spec["characteristics"])
    occupation_text = (
        f"职业 {occupation_spent}/{occupation_allowance}"
        if occupation_allowance is not None
        else f"职业 {occupation_spent}（未给 occupationFormula，未核算上限）"
    )
    print(
        f"技能点：{occupation_text}"
        f"，兴趣 {interest_spent}/{spec['characteristics']['INT'] * 2}"
    )
    return 0


def check_text(text: str, source: str, occupation_cap: int, interest_cap: int) -> tuple[str, bool]:
    spec, parse_items = parse_card(text)
    items = parse_items + validate_spec(spec, occupation_cap, interest_cap, formula_required=False)
    return report(f"检查：{source}", items)


def cmd_check(args: argparse.Namespace) -> int:
    if args.spec:
        spec = load_spec(args.spec)
        text, failed = report(
            f"检查：{args.spec}",
            validate_spec(spec, args.occupation_cap, args.interest_cap),
        )
        print(text)
        return 1 if failed else 0

    if args.file:
        file = Path(args.file)
        if not file.is_file():
            raise SpecError(f"卡片文件不存在：{args.file}")
        text, failed = check_text(file.read_text(encoding="utf-8-sig"), str(file), args.occupation_cap, args.interest_cap)
        print(text)
        return 1 if failed else 0

    scenario = args.scenario.strip()
    if not scenario:
        raise SpecError("--scenario 不能为空")
    directory = Path(args.root).resolve() / scenario / CARDS_DIR
    if not directory.is_dir():
        print(f"检查：{directory}\n  [错误] 角色卡目录不存在（先跑 prep init）\n结论：1 项错误，0 条警告，先修错误")
        return 1
    cards = sorted(directory.glob("*.md"))
    if not cards:
        print(f"检查：{directory}\n  [错误] 还没有角色卡\n结论：1 项错误，0 条警告，先修错误")
        return 1

    failed_any = False
    for card in cards:
        text, failed = check_text(card.read_text(encoding="utf-8-sig"), str(card), args.occupation_cap, args.interest_cap)
        print(text)
        failed_any = failed_any or failed
    return 1 if failed_any else 0


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    args = parse_args(argv)
    try:
        if args.command == "spec":
            return cmd_spec(args)
        if args.command == "roll":
            return cmd_roll(args)
        if args.command == "backstory":
            return cmd_backstory(args)
        if args.command == "derived":
            return cmd_derived(args)
        if args.command == "write":
            return cmd_write(args)
        return cmd_check(args)
    except SpecError as error:
        sys.stderr.write(f"{error}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
