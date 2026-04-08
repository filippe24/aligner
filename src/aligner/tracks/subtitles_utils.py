# tracks/subtitle_utils.py
import re
from pathlib import Path


def _parse_srt_time(t):
    match = re.match(r"(\d+):(\d+):(\d+),(\d+)", t)
    if not match:
        raise ValueError(f"Invalid SRT time: {t}")
    h, m, s, ms = match.groups()
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def _fmt_srt_time(sec):
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h:02}:{m:02}:{s:06.3f}".replace(".", ",")


def load_srt(path):
    segments = []
    with Path.open(path, "r", encoding="utf-8") as f:
        blocks = f.read().strip().split("\n\n")
        for block in blocks:
            lines = block.split("\n")
            if len(lines) >= 3:
                start, end = lines[1].split(" --> ")
                s = _parse_srt_time(start)
                e = _parse_srt_time(end)
                text = " ".join(lines[2:])
                segments.append((s, e, text))
    return segments


def save_srt(path, segments):
    with Path.open(path, "w", encoding="utf-8") as f:
        for i, (s, e, text) in enumerate(segments, 1):
            f.write(f"{i}\n")
            f.write(f"{_fmt_srt_time(s)} --> {_fmt_srt_time(e)}\n")
            f.write(text + "\n\n")
