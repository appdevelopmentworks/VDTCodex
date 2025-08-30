import json
import logging
from pathlib import Path
from typing import Dict, Callable, Optional

from .download import download
from .demux import demux
from .stt import transcribe, Segment
from .translate import translate_segments
from .argos import ensure_argos_pair
from .tts_voicevox import synthesize_segments
from .mux import loudnorm, mux, compress_mp4
from .subtitles import write_srt, write_vtt
from .preflight import check_environment


log = logging.getLogger(__name__)


def _mark(path: Path) -> None:
    path.write_text("ok", encoding="utf-8")


def run_job(
    url: str,
    cfg: dict,
    skip_download: bool = False,
    force: bool = False,
    progress_cb: Optional[Callable[[str, float, str], None]] = None,
) -> Dict[str, Path | str]:
    io = cfg.get("io", {})
    work_dir = Path(io.get("work_dir", "./work"))
    out_dir = Path(io.get("out_dir", "./output"))
    out_dir.mkdir(parents=True, exist_ok=True)

    # 事前チェック（足りない場合は例外）
    check_environment(cfg, skip_download=skip_download)

    steps = ["download", "demux", "stt", "translate", "tts", "loudnorm", "mux", "finalize"]
    total = len(steps)
    def _progress(step_name: str, index: int, msg: str) -> None:
        if progress_cb:
            pct = max(0.0, min(100.0, (index / total) * 100.0))
            progress_cb(step_name, pct, msg)

    # Step 1: download
    import time
    t0 = time.perf_counter()
    _progress("download", 0, "Downloading or reusing input…")
    dl_ok = work_dir / "download.ok"
    if skip_download and (work_dir / "input.mp4").exists():
        input_mp4 = work_dir / "input.mp4"
    elif dl_ok.exists() and (work_dir / "input.mp4").exists():
        input_mp4 = work_dir / "input.mp4"
    else:
        dl_cfg = cfg.get("download", {})
        fmt = dl_cfg.get("format", "bestvideo*+bestaudio/best")
        src_path = download(url, work_dir, fmt=fmt)
        input_mp4 = work_dir / "input.mp4"
        if src_path != input_mp4:
            input_mp4.write_bytes(src_path.read_bytes())
        _mark(dl_ok)
    log.info("Step download: %.2fs", time.perf_counter() - t0)
    _progress("download", 1, "Download step finished")

    # Step 2: demux
    t0 = time.perf_counter()
    _progress("demux", 1, "Demuxing video/audio…")
    dm_ok = work_dir / "demux.ok"
    if (not force) and dm_ok.exists() and (work_dir / "video_only.mp4").exists() and (work_dir / "audio.wav").exists():
        video_only = work_dir / "video_only.mp4"
        audio_wav = work_dir / "audio.wav"
    else:
        video_only, audio_wav = demux(input_mp4, work_dir)
        _mark(dm_ok)
    log.info("Step demux: %.2fs", time.perf_counter() - t0)
    _progress("demux", 2, "Demux step finished")

    # Step 3: STT
    t0 = time.perf_counter()
    _progress("stt", 2, "Transcribing audio…")
    stt_ok = work_dir / "stt.ok"
    if (not force) and stt_ok.exists() and (work_dir / "segments.json").exists():
        data = json.loads((work_dir / "segments.json").read_text(encoding="utf-8"))
        segments = [Segment(**d) for d in data]
    else:
        segments = transcribe(audio_wav, work_dir, cfg)
        _mark(stt_ok)
    log.info("Step stt: %.2fs", time.perf_counter() - t0)
    _progress("stt", 3, "STT step finished")

    # Step 4: Translate
    t0 = time.perf_counter()
    _progress("translate", 3, "Translating segments…")
    tr_ok = work_dir / "translate.ok"
    tr_cfg = cfg.get("translate", {})
    src = tr_cfg.get("source_lang", "auto")
    tgt = tr_cfg.get("target_lang", "ja")
    mode = tr_cfg.get("mode", "argos")
    # If source is auto, prefer STT-detected language if available
    if src == "auto":
        try:
            det = (work_dir / "detected_lang.txt").read_text(encoding="utf-8").strip()
            if det:
                log.info("Using STT-detected source language: %s", det)
                src = det
        except Exception:
            pass
    if mode == "argos":
        ok, msg = ensure_argos_pair(src, tgt)
        if ok:
            log.info(msg)
        else:
            log.warning(msg)
    if (not force) and tr_ok.exists() and (work_dir / "segments_translated.json").exists():
        data = json.loads((work_dir / "segments_translated.json").read_text(encoding="utf-8"))
        seg_t = [Segment(**d) for d in data]
    else:
        seg_t = translate_segments(segments, src=src, tgt=tgt, mode=mode)
        # Fallback chain: if translation looks unchanged, try alternates without keys.
        try:
            def unchanged(lst: list[Segment]) -> bool:
                for s in lst:
                    tt = (s.text_translated or "").strip()
                    if tt and tt != s.text.strip():
                        return False
                return True

            if unchanged(seg_t):
                if mode != "argos":
                    log.warning("Translation unchanged; fallback to argos…")
                    try:
                        ok, msg = ensure_argos_pair(src, tgt)
                        if ok:
                            log.info(msg)
                        else:
                            log.warning(msg)
                    except Exception as e:
                        log.warning("Argos ensure pair failed: %s", e)
                    seg_t = translate_segments(segments, src=src, tgt=tgt, mode="argos")
            if unchanged(seg_t):
                log.warning("Translation unchanged; fallback to mymemory…")
                seg_t = translate_segments(segments, src=src, tgt=tgt, mode="mymemory")
            if unchanged(seg_t):
                log.error("Translation failed across fallbacks. Proceeding with original text.")
        except Exception as e:
            log.warning("Fallback check failed: %s", e)
        (work_dir / "segments_translated.json").write_text(
            json.dumps([s.__dict__ for s in seg_t], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        _mark(tr_ok)
    log.info("Step translate: %.2fs", time.perf_counter() - t0)
    _progress("translate", 4, "Translate step finished")

    # Step 5: TTS (VOICEVOX)
    t0 = time.perf_counter()
    _progress("tts", 4, "Synthesizing voice…")
    vv = cfg.get("voicevox", {})
    audio_cfg = cfg.get("audio", {})
    voice_wav = work_dir / "dubbed.wav"
    if force or (not voice_wav.exists()):
        synthesize_segments(
            seg_t,
            voice_wav,
            host=str(vv.get("host", "127.0.0.1")),
            port=int(vv.get("port", 50021)),
            speaker_id=int(vv.get("speaker_id", 1)),
            speed=float(vv.get("speed", 1.5)),
            pitch=float(vv.get("pitch", 0.0)),
            align=bool(audio_cfg.get("align", True)),
            timeout_query=float(vv.get("timeout_query", 45.0)),
            timeout_synth=float(vv.get("timeout_synth", 90.0)),
            retries=int(vv.get("retries", 2)),
            retry_backoff=float(vv.get("retry_backoff", 1.5)),
        )
    log.info("Step tts: %.2fs", time.perf_counter() - t0)
    _progress("tts", 5, "TTS step finished")

    # Step 6: loudnorm
    t0 = time.perf_counter()
    _progress("loudnorm", 5, "Loudness normalization…")
    voice_ln = work_dir / "dubbed_ln.wav"
    if force or (not voice_ln.exists()):
        loudnorm(voice_wav, voice_ln)
    log.info("Step loudnorm: %.2fs", time.perf_counter() - t0)
    _progress("loudnorm", 6, "Loudnorm step finished")

    # Step 7: mux
    t0 = time.perf_counter()
    _progress("mux", 6, "Muxing outputs…")
    out_mp4 = out_dir / f"dubbed_{tgt}.mp4"
    out_mp3 = out_dir / f"dubbed_{tgt}.mp3"
    def _mtime(p: Path) -> float:
        try:
            return p.stat().st_mtime
        except Exception:
            return 0.0
    needs_remux = (
        force
        or (not out_mp4.exists())
        or (not out_mp3.exists())
        or (_mtime(video_only) > _mtime(out_mp4))
        or (_mtime(voice_ln) > _mtime(out_mp4))
        or (_mtime(voice_ln) > _mtime(out_mp3))
    )
    if needs_remux:
        mux(video_only, voice_ln, out_mp4, out_mp3)
    log.info("Step mux: %.2fs", time.perf_counter() - t0)
    _progress("mux", 7, "Mux step finished")

    # Step 8: text & subs（字幕は任意）
    _progress("finalize", 7, "Writing transcripts/subtitles…")
    (out_dir / "transcript_original.md").write_text(
        "\n\n".join([s.text for s in segments]), encoding="utf-8"
    )
    (out_dir / f"transcript_{tgt}.md").write_text(
        "\n\n".join([(s.text_translated or s.text) for s in seg_t]), encoding="utf-8"
    )
    subs_cfg = cfg.get("subs", {})
    if bool(subs_cfg.get("enabled", False)):
        write_srt(seg_t, out_dir / f"subs_{tgt}.srt")
        write_vtt(seg_t, out_dir / f"subs_{tgt}.vtt")

    # Optional: preview compression
    out_cfg = cfg.get("output", {})
    prev_cfg = out_cfg.get("preview", {})
    if bool(prev_cfg.get("enabled", False)):
        try:
            height = int(prev_cfg.get("height", 720))
            crf = int(prev_cfg.get("crf", 28))
            preset = str(prev_cfg.get("preset", "veryfast"))
            ab = str(prev_cfg.get("audio_bitrate", "96k"))
            out_preview = out_dir / f"dubbed_{tgt}_preview.mp4"
            # regenerate preview if forced, missing, or source mp4 is newer
            need_preview = force or (not out_preview.exists()) or (_mtime(out_mp4) > _mtime(out_preview))
            if need_preview:
                t0 = time.perf_counter()
                compress_mp4(out_mp4, out_preview, height=height, crf=crf, preset=preset, audio_bitrate=ab)
            else:
                log.info("Preview up-to-date; skipping compression")
            log.info("Step preview: %.2fs", time.perf_counter() - t0)
        except Exception as e:
            log.warning("Preview compression failed: %s", e)

    _progress("finalize", 8, "All done")

    return {
        "mp4": out_mp4,
        "mp3": out_mp3,
        "original_md": out_dir / "transcript_original.md",
        "translated_md": out_dir / f"transcript_{tgt}.md",
        "preview_mp4": out_dir / f"dubbed_{tgt}_preview.mp4",
        "srt": out_dir / f"subs_{tgt}.srt",
        "vtt": out_dir / f"subs_{tgt}.vtt",
    }


def clean_intermediate(work_dir: Path, remove_download: bool = False) -> None:
    """中間生成物を削除する。出力ディレクトリは触らない。

    remove_download=True の場合、download 済みの `input.mp4` も削除する。
    """
    targets = [
        "download.ok",
        "demux.ok",
        "stt.ok",
        "translate.ok",
        "video_only.mp4",
        "audio.wav",
        "segments.json",
        "segments_translated.json",
        "dubbed.wav",
        "dubbed_ln.wav",
    ]
    for name in targets:
        p = work_dir / name
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass
    # チャンク用ディレクトリ
    chunks = work_dir / "chunks"
    if chunks.exists():
        for cp in list(chunks.glob("**/*")):
            try:
                if cp.is_file():
                    cp.unlink()
            except Exception:
                pass
        try:
            chunks.rmdir()
        except Exception:
            pass
    # ダウンロードの扱い
    if remove_download:
        ip = work_dir / "input.mp4"
        try:
            if ip.exists():
                ip.unlink()
        except Exception:
            pass
