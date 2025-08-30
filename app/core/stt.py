import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional


log = logging.getLogger(__name__)


@dataclass
class Segment:
    start: float
    end: float
    text: str
    # Optional translated text; when present, downstream should prefer this for TTS/subs
    text_translated: str | None = None


def transcribe(audio_path: Path, work_dir: Path, cfg: dict) -> List[Segment]:
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception as e:
        log.warning("faster-whisper not available (%s). Returning placeholder segment.", e)
        return [Segment(0.0, 3.0, "Hello world")]  # placeholder for early wiring

    stt_cfg = cfg.get("stt", {})
    model_size = stt_cfg.get("model_size", "medium")
    device = stt_cfg.get("device", "cpu")
    compute_type = stt_cfg.get("compute_type", "int8")

    model = WhisperModel(model_size, device=device, compute_type=compute_type)
    vad = bool(stt_cfg.get("vad", True))
    chunk_min = int(stt_cfg.get("chunk_minutes", 0) or 0)

    segs: List[Segment] = []
    detected_lang: Optional[str] = None
    if chunk_min > 0:
        # Split audio into chunks to avoid long single-pass memory/time
        from pydub import AudioSegment

        audio = AudioSegment.from_file(audio_path)
        chunk_ms = max(1000, chunk_min * 60 * 1000)
        total = len(audio)
        chunks_dir = work_dir / "chunks"
        chunks_dir.mkdir(parents=True, exist_ok=True)
        idx = 0
        for start_ms in range(0, total, chunk_ms):
            end_ms = min(total, start_ms + chunk_ms)
            piece = audio[start_ms:end_ms]
            chunk_path = chunks_dir / f"chunk_{idx:04d}.wav"
            piece.export(chunk_path, format="wav")
            log.info("STT chunk %d: %s (%.1fs)", idx, chunk_path.name, (end_ms - start_ms) / 1000.0)
            try:
                parts, info = model.transcribe(str(chunk_path), vad_filter=vad)
                if detected_lang is None:
                    try:
                        detected_lang = getattr(info, "language", None)
                    except Exception:
                        detected_lang = None
                base = start_ms / 1000.0
                for s in parts:
                    segs.append(Segment(float(s.start) + base, float(s.end) + base, s.text.strip()))
            except Exception as e:
                log.error("STT failed on %s: %s", chunk_path.name, e)
            idx += 1
    else:
        segments_iter, info = model.transcribe(str(audio_path), vad_filter=vad)
        try:
            detected_lang = getattr(info, "language", None)
        except Exception:
            detected_lang = None
        for s in segments_iter:
            segs.append(Segment(float(s.start), float(s.end), s.text.strip()))

    # persist for reuse
    out_json = work_dir / "segments.json"
    with out_json.open("w", encoding="utf-8") as f:
        json.dump([s.__dict__ for s in segs], f, ensure_ascii=False, indent=2)
    # write detected language if available
    try:
        if detected_lang:
            (work_dir / "detected_lang.txt").write_text(str(detected_lang), encoding="utf-8")
            log.info("Detected source language (STT): %s", detected_lang)
    except Exception:
        pass
    return segs
