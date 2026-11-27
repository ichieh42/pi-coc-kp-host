#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""战役备团目录的生成与校验脚本。

  python skills/coc-prepare/scripts/prep.py init  --scenario 失眠 [--root KP_host] [--force]
  python skills/coc-prepare/scripts/prep.py check --scenario 失眠 [--root KP_host]

目录结构与结构校验点在这里定义，模板正文放在技能的 templates/ 目录（按目标相对路径同名存放）；
技能正文只描述规则，不抄写模板。
退出码：0 通过，1 校验失败，2 参数或路径错误。
"""

from __future__ import annotations

import sys
from pathlib import Path

PENDING = "<!-- 待填 -->"

# 模板目录：文件按目标相对路径同名存放，正文里的 {scenario}/{pending} 在 init 时替换。
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"

# 战役目录下的固定子目录。
PREP_DIRS = (
    "00_守秘人资料",
    "01_模组原文",
    "02_玩家资料/handouts",
    "03_角色卡",
    "04_跑团记录",
    "05_规则与流程",
)

# 结构完整性：文件 → 必须存在的段落标题。缺一段视为结构被破坏。
REQUIRED_MARKERS = {
    "00_守秘人资料/备团索引.md": ("展示材料清单", "守秘人专用材料"),
    "00_守秘人资料/模组框架.md": ("核心结构", "节奏计划", "地点索引", "NPC 索引", "时间线", "回溯关键词"),
    "00_守秘人资料/配乐提示表.md": ("可播放 URL",),
    "04_跑团记录/session_log.md": ("当前停点", "状态记录"),
    "05_规则与流程/开团导入.md": ("预期总时长",),
    "05_规则与流程/跑团格式.md": ("检定格式",),
    "05_规则与流程/文风参考.md": ("开场基调", "NPC 对白节奏"),
}

PROG = "python skills/coc-prepare/scripts/prep.py"

USAGE = f"""用法：
  {PROG} init  --scenario <战役名> [--root <父目录>] [--force]
  {PROG} check --scenario <战役名> [--root <父目录>]

子命令：
  init   建目录骨架与模板文件，已存在的文件默认保留
  check  检查目录结构、模板占位与展示材料索引

  -h, --help  显示用法；写在子命令后只看该子命令

参数：
  --scenario  战役名，落到 <root>/<战役名>
  --root      战役文件夹的父目录，默认 ./KP_host
  --force     init 时覆盖已存在的模板文件（会丢失手写内容，慎用）

模板正文来自技能目录的 templates/（文件按目标相对路径同名存放，随技能分发）。

退出码：0 完成或通过，1 check 发现错误，2 参数错误。"""

USAGE_INIT = f"""用法：
  {PROG} init --scenario <战役名> [--root <父目录>] [--force]

  建目录骨架与模板文件；已存在的文件默认保留。

参数：
  --scenario  战役名，落到 <root>/<战役名>
  --root      战役文件夹的父目录，默认 ./KP_host
  --force     覆盖已存在的模板文件（会丢失手写内容，慎用）

退出码：0 完成，2 参数错误。"""

USAGE_CHECK = f"""用法：
  {PROG} check --scenario <战役名> [--root <父目录>]

  检查目录结构、模板占位与展示材料索引。

参数：
  --scenario  战役名，落到 <root>/<战役名>
  --root      战役文件夹的父目录，默认 ./KP_host

退出码：0 通过（可能有警告），1 有错误，2 参数错误。"""

COMMAND_USAGE = {"init": USAGE_INIT, "check": USAGE_CHECK}


class UsageError(Exception):
    """参数或路径错误，退出码 2。"""


def assert_scenario_name(scenario: str) -> str:
    name = scenario.strip()
    if not name:
        raise UsageError("战役名不能为空")
    if name in (".", "..") or any(char in name for char in '\\/:*?"<>|'):
        raise UsageError(f"战役名不能包含路径分隔符或非法字符：{scenario}")
    return name


def campaign_dir(root: str, scenario: str) -> Path:
    """战役目录 = <root>/<战役名>，默认 root 为当前目录下的 KP_host。"""
    return Path(root).resolve() / assert_scenario_name(scenario)


def load_templates(directory: Path | None = None) -> dict[str, str]:
    """读取模板目录：{相对路径: 正文}，相对路径即战役目录里的落点。"""
    base = TEMPLATES_DIR if directory is None else Path(directory)
    if not base.is_dir():
        raise UsageError(f"模板目录不存在：{base}")
    return {
        path.relative_to(base).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(base.rglob("*"))
        if path.is_file()
    }


def render_template(body: str, name: str) -> str:
    return body.replace("{scenario}", name).replace("{pending}", PENDING)


def init_prep(root: str, scenario: str, force: bool = False) -> tuple[Path, list[str], list[str]]:
    name = assert_scenario_name(scenario)
    directory = campaign_dir(root, name)
    created: list[str] = []
    skipped: list[str] = []

    for rel in PREP_DIRS:
        target = directory / rel
        if target.exists():
            continue
        target.mkdir(parents=True, exist_ok=True)
        created.append(f"{rel}/")

    for rel, body in load_templates().items():
        target = directory / rel
        if target.exists() and not force:
            skipped.append(rel)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_template(body, name), encoding="utf-8", newline="\n")
        created.append(rel)

    return directory, created, skipped


def list_files(directory: Path) -> list[str]:
    return sorted(
        str(entry.relative_to(directory)).replace("\\", "/")
        for entry in directory.rglob("*")
        if entry.is_file()
    )


def check_prep(root: str, scenario: str) -> tuple[Path, list[tuple[str, str]]]:
    """校验备团目录：error 阻断"模组已就绪"，warn 只提示别忘了。"""
    directory = campaign_dir(root, scenario)
    items: list[tuple[str, str]] = []

    if not directory.is_dir():
        return directory, [("error", f"战役目录不存在（先跑 init）：{directory}")]

    for rel in PREP_DIRS:
        if not (directory / rel).is_dir():
            items.append(("error", f"缺少目录 {rel}/"))

    for rel, markers in REQUIRED_MARKERS.items():
        target = directory / rel
        if not target.exists():
            items.append(("error", f"缺少文件 {rel}"))
            continue
        text = target.read_text(encoding="utf-8-sig")
        for marker in markers:
            if marker not in text:
                items.append(("error", f"{rel} 缺少「{marker}」段落"))
        if PENDING in text:
            items.append(("warn", f"{rel} 仍是模板占位，没有填写"))

    source_dir = directory / "01_模组原文"
    if source_dir.is_dir():
        files = [rel for rel in list_files(source_dir) if rel != "README.txt"]
        if not files:
            items.append(("error", "01_模组原文/ 还没有模组原件"))
        elif not any(rel.lower().endswith(".txt") for rel in files):
            items.append(("warn", "01_模组原文/ 没有提取的 .txt，检索原文前先转成文本"))

    handouts_dir = directory / "02_玩家资料/handouts"
    index_file = directory / "00_守秘人资料/备团索引.md"
    if handouts_dir.is_dir() and index_file.exists():
        index_text = index_file.read_text(encoding="utf-8-sig")
        for rel in list_files(handouts_dir):
            if rel not in index_text and Path(rel).name not in index_text:
                items.append(("warn", f"handouts/{rel} 没有写进备团索引"))

    card_dir = directory / "03_角色卡"
    if card_dir.is_dir() and not list_files(card_dir):
        items.append(("warn", "03_角色卡/ 还是空的"))

    return directory, items


def report_init(directory: Path, created: list[str], skipped: list[str]) -> str:
    lines = [f"已生成：{directory}"]
    if created:
        lines.append(f"  新建 {len(created)} 项：")
        lines.extend(f"    + {rel}" for rel in created)
    if skipped:
        lines.append(f"  保留 {len(skipped)} 个已有文件（未覆盖）：")
        lines.extend(f"    = {rel}" for rel in skipped)
    lines.append("下一步：把模组原件放进 01_模组原文/ 并另存一份 .txt，填 00_守秘人资料/模组框架.md 与备团索引.md。")
    return "\n".join(lines)


def report_check(directory: Path, items: list[tuple[str, str]]) -> tuple[str, bool]:
    errors = [item for item in items if item[0] == "error"]
    warns = [item for item in items if item[0] == "warn"]
    lines = [f"检查：{directory}"]
    for level, message in items:
        lines.append(f"  [{'错误' if level == 'error' else '警告'}] {message}")
    if not items:
        lines.append("  [通过] 目录结构、索引与记录都在位")
    if errors:
        lines.append(f"结论：{len(errors)} 项错误，{len(warns)} 条警告，先修错误")
    else:
        lines.append(f"结论：结构通过（{len(warns)} 条警告，按需补齐后再宣布备团完成）")
    return "\n".join(lines), bool(errors)


def parse_args(argv: list[str]) -> tuple[str, str, str, bool]:
    if not argv:
        raise UsageError(f"未知子命令：(空)\n\n{USAGE}")
    command = argv[0]
    if command in ("-h", "--help"):
        print(USAGE)
        raise SystemExit(0)
    if command not in ("init", "check"):
        raise UsageError(f"未知子命令：{command}\n\n{USAGE}")

    scenario = ""
    root = "KP_host"
    force = False
    index = 1
    while index < len(argv):
        arg = argv[index]
        if arg in ("--scenario", "--root"):
            value = argv[index + 1] if index + 1 < len(argv) else ""
            if not value:
                raise UsageError(f"{arg} 缺少取值")
            if arg == "--scenario":
                scenario = value
            else:
                root = value
            index += 2
            continue
        if arg == "--force":
            force = True
        elif arg in ("-h", "--help"):
            print(COMMAND_USAGE[command])
            raise SystemExit(0)
        else:
            raise UsageError(f"未知参数：{arg}\n\n{USAGE}")
        index += 1

    if not scenario:
        raise UsageError(f"缺少 --scenario\n\n{USAGE}")
    return command, scenario, root, force


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    try:
        command, scenario, root, force = parse_args(argv)
        if command == "init":
            directory, created, skipped = init_prep(root, scenario, force)
            print(report_init(directory, created, skipped))
            return 0
        directory, items = check_prep(root, scenario)
        text, failed = report_check(directory, items)
        print(text)
        return 1 if failed else 0
    except UsageError as error:
        sys.stderr.write(f"{error}\n")
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
