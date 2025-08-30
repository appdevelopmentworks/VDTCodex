from pathlib import Path
from typing import List

from .stt import Segment


def _fmt_ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    hh = ms // 3600000
    ms -= hh * 3600000
    mm = ms // 60000
    ms -= mm * 60000
    ss = ms // 1000
    ms -= ss * 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def write_srt(segments: List[Segment], out_path: Path) -> Path:
    lines = []
    for i, s in enumerate(segments, 1):
        lines.append(str(i))
        lines.append(f"{_fmt_ts(s.start)} --> {_fmt_ts(s.end)}")
        lines.append(s.text_translated or s.text)
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path


def write_vtt(segments: List[Segment], out_path: Path) -> Path:
    lines = ["WEBVTT", ""]
    for s in segments:
        start = _fmt_ts(s.start).replace(",", ".")
        end = _fmt_ts(s.end).replace(",", ".")
        lines.append(f"{start} --> {end}")
        lines.append(s.text_translated or s.text)
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return out_path
