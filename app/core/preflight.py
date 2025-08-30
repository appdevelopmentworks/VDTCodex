from __future__ import annotations

import shutil
import logging
from pathlib import Path

import requests


log = logging.getLogger(__name__)


def _require_cmd(cmd: str) -> None:
    if shutil.which(cmd) is None:
        raise RuntimeError(f"コマンド '{cmd}' が見つかりません。インストールして PATH を設定してください。")


def _needs_download(work_dir: Path, skip_download: bool) -> bool:
    if skip_download and (work_dir / "input.mp4").exists():
        return False
    if (work_dir / "download.ok").exists() and (work_dir / "input.mp4").exists():
        return False
    return True


def _needs_voicevox(work_dir: Path) -> bool:
    # 既に合成済みならスキップ可能
    return not (work_dir / "dubbed.wav").exists()


def check_environment(cfg: dict, skip_download: bool = False) -> None:
    """実行前の簡易環境チェックを行う。

    - ffmpeg の存在（常に）
    - yt-dlp の存在（DL が必要な場合のみ）
    - VOICEVOX ENGINE の稼働確認（未合成のとき）
    いずれかが満たされない場合は RuntimeError を送出する。
    """
    io = cfg.get("io", {})
    work_dir = Path(io.get("work_dir", "./work"))
    vv = cfg.get("voicevox", {})

    # ffmpeg は必須
    _require_cmd("ffmpeg")

    # yt-dlp は必要時のみ
    if _needs_download(work_dir, skip_download):
        _require_cmd("yt-dlp")

    # VOICEVOX は未合成時のみ確認
    if _needs_voicevox(work_dir):
        host = str(vv.get("host", "127.0.0.1"))
        port = int(vv.get("port", 50021))
        url = f"http://{host}:{port}/version"
        try:
            r = requests.get(url, timeout=3)
            r.raise_for_status()
            log.info("VOICEVOX ENGINE 稼働確認: %s", r.text.strip())
        except Exception as e:
            raise RuntimeError(
                f"VOICEVOX ENGINE に接続できませんでした（{url}）。\n"
                "VOICEVOX を起動してから再実行してください。"
            ) from e

