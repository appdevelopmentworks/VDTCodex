import logging
import subprocess
from pathlib import Path


log = logging.getLogger(__name__)


def loudnorm(input_wav: Path, out_wav: Path) -> Path:
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_wav),
        "-af",
        "loudnorm",
        str(out_wav),
    ]
    log.info("Loudnorm: %s", " ".join(cmd))
    subprocess.run(cmd, check=True)
    return out_wav


def mux(video_only: Path, dubbed_wav: Path, out_mp4: Path, out_mp3: Path) -> tuple[Path, Path]:
    # Pad audio with silence to match video length if needed, and cut excess audio
    # when audio is longer than video. This avoids truncating the video early.
    cmd_mp4 = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_only),
        "-i",
        str(dubbed_wav),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-af",
        "apad",
        "-shortest",
        str(out_mp4),
    ]
    log.info("Mux MP4: %s", " ".join(cmd_mp4))
    subprocess.run(cmd_mp4, check=True)

    cmd_mp3 = [
        "ffmpeg",
        "-y",
        "-i",
        str(dubbed_wav),
        "-vn",
        "-c:a",
        "libmp3lame",
        str(out_mp3),
    ]
    log.info("Export MP3: %s", " ".join(cmd_mp3))
    subprocess.run(cmd_mp3, check=True)
    return out_mp4, out_mp3


def compress_mp4(
    input_mp4: Path,
    out_mp4: Path,
    height: int = 720,
    crf: int = 28,
    preset: str = "veryfast",
    audio_bitrate: str = "96k",
) -> Path:
    """Create a smaller preview MP4 by re-encoding video and audio.

    - Video: H.264 (`libx264`) with `-crf` and `-preset`, scaled to given height (width auto)
    - Audio: AAC with specified bitrate
    """
    vf = ["-vf", f"scale=-2:{int(height)}"] if height and height > 0 else []
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(input_mp4),
        *vf,
        "-c:v",
        "libx264",
        "-crf",
        str(int(crf)),
        "-preset",
        preset,
        "-movflags",
        "+faststart",
        "-c:a",
        "aac",
        "-b:a",
        str(audio_bitrate),
        str(out_mp4),
    ]
    log.info("Compress MP4 (preview): %s", " ".join(cmd))
    subprocess.run(cmd, check=True)
    return out_mp4
