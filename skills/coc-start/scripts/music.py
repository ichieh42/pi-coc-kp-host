#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""开团的场景配乐脚本。

  python scripts/music.py play|switch|cut|resume|stop [--url <URL>]
                         [--state-file <路径>] [--dry-run]

开浏览器、系统静音、关标签页与状态文件都只在这里定义；技能正文只描述用法。
退出码：0 成功，1 执行失败（浏览器打不开、无法静音），2 参数错误。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

STATE_FILE = os.path.join(tempfile.gettempdir(), "coc-kp-host-music.json")

# 配乐动作的测试/预演开关：--dry-run 时只把动作打到 stderr，不碰浏览器与音量。
DRY_RUN = False

VIDEO_ID_PATTERNS = (
    re.compile(r"[?&]v=([A-Za-z0-9_-]{6,})"),
    re.compile(r"youtu\.be/([A-Za-z0-9_-]{6,})"),
    re.compile(r"[?&]list=([A-Za-z0-9_-]+)"),
)


class UsageError(Exception):
    """参数或用法错误，退出码 2。"""


def read_state(state_file: str) -> dict:
    try:
        with open(state_file, encoding="utf-8") as handle:
            data = json.load(handle)
        return {"url": data.get("url") or "", "muted": bool(data.get("muted"))}
    except (OSError, json.JSONDecodeError, AttributeError):
        return {"url": "", "muted": False}


def write_state(state_file: str, state: dict) -> None:
    # 状态只用来关上一段配乐的标签页，写不进去也不影响本次动作。
    try:
        with open(state_file, "w", encoding="utf-8") as handle:
            json.dump(state, handle)
    except OSError:
        pass


def video_id(url: str) -> str:
    for pattern in VIDEO_ID_PATTERNS:
        match = pattern.search(url)
        if match:
            return match.group(1)
    return ""


def try_run(command: str, args: list[str]) -> bool:
    try:
        subprocess.run(
            [command, *args],
            timeout=8,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def trace(action: str, detail: str = "") -> bool:
    sys.stderr.write(f"[dry-run] {action} {detail}".rstrip() + "\n")
    return True


def open_url(url: str) -> bool:
    if DRY_RUN:
        return trace("open", url)
    if sys.platform == "darwin":
        return try_run("open", [url])
    if sys.platform == "win32":
        return try_run("cmd", ["/c", "start", "", url])
    return try_run("xdg-open", [url])


def set_muted(muted: bool) -> bool:
    if DRY_RUN:
        return trace("mute", "true" if muted else "false")
    if sys.platform == "darwin":
        return try_run("osascript", ["-e", f"set volume output muted {'true' if muted else 'false'}"])
    if sys.platform == "win32":
        toggle = (
            '[DllImport("user32.dll")] public static extern IntPtr SendMessage'
            "(IntPtr hWnd, uint Msg, IntPtr wParam, IntPtr lParam);"
        )
        script = (
            f"Add-Type -Namespace Coc -Name Audio -MemberDefinition '{toggle}'; "
            "[Coc.Audio]::SendMessage([IntPtr]0xffff, 0x0319, [IntPtr]::Zero, [IntPtr]0x80000)"
        )
        return try_run("powershell", ["-NoProfile", "-Command", script])
    target = "@DEFAULT_SINK@" if os.environ.get("XDG_CURRENT_DESKTOP") else "Master"
    if try_run("pactl", ["set-sink-mute", target, "1" if muted else "0"]):
        return True
    return try_run("amixer", ["-D", "pulse", "sset", "Master", "mute" if muted else "unmute"])


def close_tab(match: str) -> None:
    if DRY_RUN:
        trace("close", match)
        return
    if sys.platform != "darwin" or not match:
        return
    for browser in ("Google Chrome", "Brave Browser", "Microsoft Edge", "Arc", "Chromium", "Vivaldi"):
        script = (
            f'tell application "System Events" to set r to (name of processes) contains "{browser}"\n'
            f'if r then tell application "{browser}"\n'
            "  repeat with w in windows\n    repeat with t in (tabs of w)\n"
            f'      try\n        if (URL of t contains "{match}") then close t\n      end try\n'
            "    end repeat\n  end repeat\nend tell"
        )
        try_run("osascript", ["-e", script])
    safari = (
        'tell application "System Events" to set r to (name of processes) contains "Safari"\n'
        'if r then tell application "Safari"\n  repeat with w in windows\n    repeat with t in (tabs of w)\n'
        f'      try\n        if (URL of t contains "{match}") then close t\n      end try\n'
        "    end repeat\n  end repeat\nend tell"
    )
    try_run("osascript", ["-e", safari])


def apply_mute(desired: bool, state: dict) -> tuple[bool, bool]:
    if state["muted"] == desired:
        return True, desired
    ok = set_muted(desired)
    return ok, desired if ok else state["muted"]


def handle_music(action: str, url: str, state_file: str) -> tuple[str, bool]:
    state = read_state(state_file)

    if action in ("play", "switch"):
        if not url:
            raise UsageError(f"{action} 需要 --url 参数")
        close_tab(video_id(state["url"]))
        opened = open_url(url)
        mute_ok, muted = apply_mute(False, state)
        write_state(state_file, {"url": url, "muted": muted})
        if not opened:
            return f"无法自动打开浏览器，请手动打开：{url}", False
        note = "" if mute_ok else "（当前平台无法自动控制静音，请手动确认）"
        return f"已打开配乐：{url}{note}", True

    if action == "cut":
        mute_ok, muted = apply_mute(True, state)
        write_state(state_file, {**state, "muted": muted})
        return ("已静音。" if mute_ok else "当前平台无法自动控制音量，请手动静音。"), mute_ok

    if action == "resume":
        mute_ok, muted = apply_mute(False, state)
        write_state(state_file, {**state, "muted": muted})
        return ("已恢复声音。" if mute_ok else "当前平台无法自动控制音量，请手动恢复。"), mute_ok

    mute_ok, muted = apply_mute(True, state)
    close_tab(video_id(state["url"]))
    write_state(state_file, {"url": "", "muted": muted})
    return ("配乐已停止并静音。" if mute_ok else "当前平台无法自动控制音量，请手动停止。"), mute_ok


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="music.py",
        description="开团场景配乐",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "动作：play 开新曲目，switch 关旧标签再开新曲目，cut 静音，"
            "resume 恢复声音，stop 关标签并静音；play/switch 需要 --url。\n"
            "退出码：0 成功，1 浏览器或系统音量控制失败，2 参数错误。"
        ),
    )
    parser.add_argument("action", choices=("play", "switch", "cut", "resume", "stop"), help="配乐动作")
    parser.add_argument("--url", default="", help="曲目 URL，play/switch 必填")
    parser.add_argument("--state-file", default=STATE_FILE, help="记录当前曲目的状态文件")
    parser.add_argument("--dry-run", action="store_true", help="只打印动作，不开浏览器也不改系统音量")
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    global DRY_RUN
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass

    args = parse_args(argv)
    DRY_RUN = args.dry_run
    try:
        text, ok = handle_music(args.action, args.url, args.state_file)
    except UsageError as error:
        sys.stderr.write(f"{error}\n")
        return 2
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
