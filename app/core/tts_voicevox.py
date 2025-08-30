import io
import logging
from typing import Iterable, List
from pathlib import Path

import time
import requests
from pydub import AudioSegment

from .stt import Segment

log = logging.getLogger(__name__)


def _speak_once(
    text: str,
    speaker: int,
    host: str,
    port: int,
    speed: float,
    pitch: float,
    timeout_query: float = 30.0,
    timeout_synth: float = 60.0,
) -> AudioSegment:
    base = f"http://{host}:{port}"
    q = requests.post(
        f"{base}/audio_query",
        params={"text": text, "speaker": speaker},
        timeout=timeout_query,
    )
    q.raise_for_status()
    query = q.json()
    query["speedScale"] = float(speed)
    query["pitchScale"] = float(pitch)

    s = requests.post(
        f"{base}/synthesis",
        params={"speaker": speaker},
        json=query,
        timeout=timeout_synth,
    )
    s.raise_for_status()
    return AudioSegment.from_file(io.BytesIO(s.content), format="wav")


def _clamp(lo: float, hi: float, v: float) -> float:
    return max(lo, min(hi, v))


def synthesize_segments(
    segments: Iterable[Segment],
    out_wav: Path,
    host: str,
    port: int,
    speaker_id: int,
    speed: float,
    pitch: float,
    align: bool = True,
    timeout_query: float = 30.0,
    timeout_synth: float = 60.0,
    retries: int = 1,
    retry_backoff: float = 1.5,
) -> Path:
    audio_parts: List[AudioSegment] = []
    seg_list = list(segments)
    n = len(seg_list)
    current_ms = 0
    for idx, seg in enumerate(seg_list):
        target_ms = max(0, int(round((seg.end - seg.start) * 1000)))
        desired_start_ms = int(round(float(seg.start) * 1000))
        # Add leading silence so that this segment begins at its original start time
        if align and desired_start_ms > current_ms:
            audio_parts.append(AudioSegment.silent(duration=desired_start_ms - current_ms))
            current_ms = desired_start_ms

        # Prefer translated text if available
        speak_text = (seg.text_translated or seg.text or "").strip()
        try:
            def attempt(scale_speed: float) -> AudioSegment:
                last_exc: Exception | None = None
                for i in range(max(1, int(retries) + 1)):
                    try:
                        return _speak_once(
                            speak_text,
                            speaker_id,
                            host,
                            port,
                            scale_speed,
                            pitch,
                            timeout_query=timeout_query,
                            timeout_synth=timeout_synth,
                        )
                    except Exception as e:  # timeout or connection
                        last_exc = e
                        if i < int(retries):
                            delay = (retry_backoff ** i)
                            log.warning(
                                "VOICEVOX request failed (try %d/%d): %s; retrying in %.1fs",
                                i + 1,
                                int(retries) + 1,
                                e,
                                delay,
                            )
                            time.sleep(delay)
                # exhausted
                if last_exc:
                    raise last_exc
                raise RuntimeError("VOICEVOX request failed")

            if align and target_ms > 0 and speak_text:
                # 1st pass (speed=1.0) to estimate duration
                tmp = attempt(1.0)
                if len(tmp) == 0:
                    tmp = AudioSegment.silent(duration=target_ms)
                ratio = target_ms / max(1, len(tmp))
                # Allow broader auto-scaling, but do not trim longer outputs
                scale = _clamp(0.70, 1.50, ratio)
                a = attempt(scale)
                # If much shorter than target, pad to target (avoid early finish)
                slack = 120
                if len(a) + slack < target_ms:
                    a = a + AudioSegment.silent(duration=max(0, target_ms - len(a)))
            else:
                a = attempt(speed)
        except Exception as e:
            log.error("VOICEVOX synthesis failed; inserting silence: %s", e)
            a = AudioSegment.silent(duration=target_ms or 1000)

        audio_parts.append(a)
        current_ms += len(a)

        # Preserve timeline to next segment start: add silence if we're ahead of schedule
        if align and idx < n - 1:
            next_start_ms = int(round(float(seg_list[idx + 1].start) * 1000))
            if next_start_ms > current_ms:
                audio_parts.append(AudioSegment.silent(duration=next_start_ms - current_ms))
                current_ms = next_start_ms

    if not audio_parts:
        AudioSegment.silent(duration=1000).export(out_wav, format="wav")
        return out_wav

    result = sum(audio_parts[1:], audio_parts[0]) if len(audio_parts) > 1 else audio_parts[0]
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    result.export(out_wav, format="wav")
    return out_wav
