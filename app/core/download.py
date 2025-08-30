import logging
import subprocess
import sys
from pathlib import Path
from typing import Optional


log = logging.getLogger(__name__)


def download(url: str, work_dir: Path, video_id: Optional[str] = None, fmt: str = "bestvideo*+bestaudio/best") -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    out_tmpl = str(work_dir / "%(id)s.%(ext)s")

    # Use current Python to invoke yt_dlp as a module to avoid Windows launcher
    # issues when multiple venvs exist (wrapper .exe may point to another python).
    cmd = [sys.executable, "-m", "yt_dlp", "-f", fmt, "-o", out_tmpl, url]
    log.info("Running yt-dlp: %s", " ".join(cmd))
    subprocess.run(cmd, check=True)

    if video_id:
        expected = next(work_dir.glob(f"{video_id}.*"), None)
        if expected:
            return expected

    # pick the newest mp4/mkv/webm
    candidates = sorted(
        list(work_dir.glob("*.mp4")) + list(work_dir.glob("*.mkv")) + list(work_dir.glob("*.webm")),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not candidates:
        raise FileNotFoundError("Downloaded file not found in work dir")
    return candidates[0]
