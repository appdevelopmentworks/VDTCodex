import logging
import subprocess
from pathlib import Path


log = logging.getLogger(__name__)


def demux(input_path: Path, work_dir: Path) -> tuple[Path, Path]:
    work_dir.mkdir(parents=True, exist_ok=True)
    video_only = work_dir / "video_only.mp4"
    audio_wav = work_dir / "audio.wav"

    cmd_v = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-an",
        "-c:v",
        "copy",
        str(video_only),
    ]
    cmd_a = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(audio_wav),
    ]
    log.info("Demux video: %s", " ".join(cmd_v))
    subprocess.run(cmd_v, check=True)
    log.info("Demux audio: %s", " ".join(cmd_a))
    subprocess.run(cmd_a, check=True)
    return video_only, audio_wav

