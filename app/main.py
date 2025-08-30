import argparse
import logging
import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from app.core.pipeline import run_job

try:
    # Optional import; only used when --gui is specified
    from app.gui import main as gui_main  # type: ignore
except Exception:
    gui_main = None  # type: ignore


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "app.log"
    # Rotating log: 10MB x 5
    from logging.handlers import RotatingFileHandler

    file_handler = RotatingFileHandler(log_path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8")
    stream_handler = logging.StreamHandler()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[file_handler, stream_handler],
    )


def load_config(config_path: Path) -> dict:
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def overlay_config(cfg: dict, args: argparse.Namespace) -> dict:
    cfg = cfg.copy()
    io = cfg.setdefault("io", {})
    translate = cfg.setdefault("translate", {})
    voicevox = cfg.setdefault("voicevox", {})
    audio = cfg.setdefault("audio", {})
    subs = cfg.setdefault("subs", {})
    output = cfg.setdefault("output", {})
    preview = output.setdefault("preview", {})

    if args.work_dir:
        io["work_dir"] = args.work_dir
    if args.out_dir:
        io["out_dir"] = args.out_dir
    if args.target_lang:
        translate["target_lang"] = args.target_lang
    if getattr(args, "source_lang", None):
        translate["source_lang"] = args.source_lang
    if args.translate_mode:
        translate["mode"] = args.translate_mode
    if args.speaker_id is not None:
        voicevox["speaker_id"] = args.speaker_id
    if args.speed is not None:
        voicevox["speed"] = args.speed
    if args.pitch is not None:
        voicevox["pitch"] = args.pitch

    if getattr(args, "align", None) is not None:
        audio["align"] = bool(args.align)
    if getattr(args, "subs", None) is not None:
        subs["enabled"] = bool(args.subs)

    # preview overrides
    if getattr(args, "preview", None) is not None:
        preview["enabled"] = bool(args.preview)
    if getattr(args, "preview_height", None) is not None:
        preview["height"] = int(args.preview_height)
    if getattr(args, "preview_crf", None) is not None:
        preview["crf"] = int(args.preview_crf)
    if getattr(args, "preview_preset", None):
        preview["preset"] = str(args.preview_preset)
    if getattr(args, "preview_audio_bitrate", None):
        preview["audio_bitrate"] = str(args.preview_audio_bitrate)

    return cfg


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="VDTO - YouTube dubbing & translation app")
    p.add_argument("--url", type=str, help="YouTube URL")
    p.add_argument("--config", type=str, default="config.yaml")
    p.add_argument("--gui", action="store_true", help="Launch GUI instead of CLI pipeline")
    p.add_argument("--work-dir", type=str)
    p.add_argument("--out-dir", type=str)
    p.add_argument("--target-lang", type=str)
    p.add_argument("--source-lang", type=str, help="Source language (e.g., en, ja, auto)")
    p.add_argument("--translate-mode", type=str, choices=["argos", "google", "deepl", "groq", "gemini", "mymemory"]) 
    p.add_argument("--speaker-id", type=int)
    p.add_argument("--speed", type=float)
    p.add_argument("--pitch", type=float)
    p.add_argument("--skip-download", action="store_true", help="Use existing input.mp4 in work dir")
    p.add_argument("--align", dest="align", action="store_true", help="Align TTS duration to segment length")
    p.add_argument("--no-align", dest="align", action="store_false", help="Disable alignment")
    p.add_argument("--subs", dest="subs", action="store_true", help="Enable subtitles output (SRT/VTT)")
    p.add_argument("--no-subs", dest="subs", action="store_false", help="Disable subtitles output")
    p.add_argument("--force", action="store_true", help="Force re-run ignoring cached intermediates")
    # Preview compression options
    p.add_argument("--preview", dest="preview", action="store_true", help="Also output a compressed preview MP4")
    p.add_argument("--no-preview", dest="preview", action="store_false")
    p.add_argument("--preview-height", type=int, help="Preview height (keep aspect). Default 720")
    p.add_argument("--preview-crf", type=int, help="Preview CRF (quality). Default 28 (lower=better)")
    p.add_argument("--preview-preset", type=str, help="x264 preset. Default veryfast")
    p.add_argument("--preview-audio-bitrate", type=str, help="Audio bitrate for preview (e.g., 96k)")
    p.set_defaults(align=None, subs=None)
    return p.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()

    # GUI mode: launch if requested
    if getattr(args, "gui", False):
        if gui_main is None:
            raise RuntimeError("GUI components not available. Ensure PySide6 is installed.")
        gui_main()
        return

    cfg = load_config(Path(args.config))
    cfg = overlay_config(cfg, args)

    log_dir = Path(cfg.get("runtime", {}).get("log_dir", "./logs"))
    setup_logging(log_dir)

    work_dir = Path(cfg.get("io", {}).get("work_dir", "./work"))
    out_dir = Path(cfg.get("io", {}).get("out_dir", "./output"))
    work_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not args.url:
        raise SystemExit("--url is required in CLI mode. Use --gui for GUI.")

    def _cli_progress(step: str, pct: float, msg: str) -> None:
        try:
            print(f"[PROGRESS] {pct:5.1f}% {step}: {msg}")
        except Exception:
            pass

    outputs = run_job(
        url=args.url,
        cfg=cfg,
        skip_download=args.skip_download,
        force=bool(getattr(args, "force", False)),
        progress_cb=_cli_progress,
    )
    print("Outputs:")
    for k, v in outputs.items():
        if isinstance(v, (list, tuple)):
            for item in v:
                print(f"- {k}: {item}")
        else:
            print(f"- {k}: {v}")


if __name__ == "__main__":
    main()
