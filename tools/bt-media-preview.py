"""Replay one track from a single Toolbox snapshot, without touching the unit."""
import argparse
from bisect import bisect_right
from pathlib import Path
import re

STAMP = re.compile(r"\[(\d+):(\d{2})(?:[.:](\d{1,3}))?\]")
POSITION = re.compile(r"\bplayback_pos\s*=\s*['\"]?(\d+)\b", re.I)
COVER = re.compile(r"responseCoverArt\s+'([^']*)'", re.I)


def read_lyrics(text):
    offset = re.search(r"\[offset:([+-]?\d+)\]", text, re.I)
    shift = int(offset[1]) if offset else 0
    rows = []
    for line in text.splitlines():
        words = STAMP.sub("", line).strip()
        for minutes, seconds, fraction in STAMP.findall(line):
            ms = (int(minutes) * 60 + int(seconds)) * 1000
            rows.append((ms + int(fraction.ljust(3, "0")) - shift, words))
    rows.sort(key=lambda row: row[0])
    if not rows:
        raise ValueError("LRC 文件中没有时间标签")
    return [row[0] for row in rows], [row[1] for row in rows]


def replay(lines, lyrics, scale):
    times, words = lyrics
    for line in lines:
        if "trackchangedind" in line.lower():
            yield "检测到切歌，停止单曲回放"
            return
        cover = COVER.search(line)
        if cover:
            yield "封面引用 " + (cover[1] or "（空）")
        position = POSITION.search(line)
        if not position:
            continue
        status = re.search(r"\bstatus\s*=\s*['\"]?(-?\d+)", line, re.I)
        raw = int(position[1])
        if (status and int(status[1]) != 0) or raw >= 0xFFFFFFFF:
            continue
        ms = raw * scale
        index = bisect_right(times, ms) - 1
        yield f"{ms:8d} ms  {words[index] if index >= 0 else ''}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="截取单曲对应的日志片段")
    parser.add_argument("lrc", type=Path, help="UTF-8 时间戳歌词")
    parser.add_argument("--unit", required=True, choices=["ms", "s"])
    args = parser.parse_args()
    lyrics = read_lyrics(args.lrc.read_text(encoding="utf-8-sig"))
    with args.log.open(encoding="utf-8", errors="replace") as lines:
        for event in replay(lines, lyrics, 1000 if args.unit == "s" else 1):
            print(event)
