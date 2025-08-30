import logging
from typing import List, Optional

from .stt import Segment

log = logging.getLogger(__name__)


def _norm_lang(code: Optional[str]) -> Optional[str]:
    if not code:
        return code
    c = code.strip().lower()
    # common normalizations
    if c in {"jp", "ja-jp"}:
        return "ja"
    if c in {"en-us", "en-gb"}:
        return "en"
    return c


def translate_segments(segments: List[Segment], src: str, tgt: str, mode: str = "argos") -> List[Segment]:
    src = _norm_lang(src) or "auto"
    tgt = _norm_lang(tgt) or "ja"
    texts = [s.text for s in segments]
    log.info("Translate start mode=%s src=%s tgt=%s count=%d", mode, src, tgt, len(texts))

    if mode == "argos":
        try:
            import argostranslate.translate as argos
        except Exception as e:
            log.warning("Argos not available (%s). Returning passthrough text.", e)
            return [Segment(s.start, s.end, s.text) for s in segments]

        installed = argos.get_installed_languages()
        to_lang: Optional[object] = next((l for l in installed if getattr(l, "code", None) == tgt), None)
        if not to_lang:
            log.warning("Argos target language '%s' not installed. Passthrough.", tgt)
            translated = texts
        else:
            if src == "auto":
                from_lang = None
                for l in installed:
                    try:
                        _ = l.get_translation(to_lang)  # type: ignore[attr-defined]
                        from_lang = l
                        break
                    except Exception:
                        continue
            else:
                from_lang = next((l for l in installed if getattr(l, "code", None) == src), None)
            if not from_lang:
                log.warning("Argos source language not found ('%s'). Passthrough.", src)
                translated = texts
            else:
                try:
                    tr = from_lang.get_translation(to_lang)  # type: ignore[attr-defined]
                    translated = [tr.translate(x) for x in texts]
                except Exception as e:
                    log.error("Argos translate failed: %s", e)
                    translated = texts
    elif mode == "google":
        from os import getenv
        import requests

        key = getenv("GOOGLE_API_KEY")
        if not key:
            log.warning("GOOGLE_API_KEY missing. Returning passthrough text.")
            translated = texts
        else:
            # Minimal freeform call (placeholder). Replace with official client if needed.
            url = "https://translation.googleapis.com/language/translate/v2"
            translated = []
            for t in texts:
                try:
                    r = requests.post(url, params={"key": key}, json={"q": t, "target": tgt})
                    r.raise_for_status()
                    translated.append(r.json()["data"]["translations"][0]["translatedText"])
                except Exception as e:
                    log.error("Google translate failed: %s", e)
                    translated.append(t)
    elif mode == "groq":
        # Groq OpenAI-compatible API (chat.completions)
        # Requires: GROQ_API_KEY in environment. Optional: GROQ_MODEL (default: openai/gpt-oss-120b)
        from os import getenv
        import requests

        key = getenv("GROQ_API_KEY")
        model = getenv("GROQ_MODEL") or "openai/gpt-oss-120b"
        if not key:
            log.warning("GROQ_API_KEY missing. Returning passthrough text.")
            translated = texts
        else:
            base = getenv("GROQ_BASE_URL") or "https://api.groq.com/openai/v1"
            url = f"{base.rstrip('/')}/chat/completions"
            headers = {
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
            }
            translated = []
            for t in texts:
                if not t:
                    translated.append("")
                    continue
                prompt = (
                    f"Translate the following text from '{src}' to '{tgt}'.\n"
                    "Return only the translated text without any extra commentary.\n"
                    "If the source is 'auto', first detect it.\n\n"
                    f"Text: {t}"
                )
                payload = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": "You are a precise translator."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                }
                try:
                    r = requests.post(url, json=payload, headers=headers, timeout=30)
                    r.raise_for_status()
                    data = r.json()
                    choice = (data.get("choices") or [{}])[0]
                    message = (choice.get("message") or {}).get("content")
                    out = (message or "").strip() or t
                    translated.append(out)
                except Exception as e:
                    log.error("Groq translate failed: %s", e)
                    translated.append(t)
    elif mode == "gemini":
        from os import getenv
        key = getenv("GEMINI_API_KEY")
        if not key:
            log.warning("GEMINI_API_KEY missing. Returning passthrough text.")
            translated = texts
        else:
            try:
                import google.generativeai as genai  # type: ignore
            except Exception as e:
                log.warning("google-generativeai not available (%s). Passthrough.", e)
                translated = texts
            else:
                try:
                    genai.configure(api_key=key)
                    model = genai.GenerativeModel("gemini-1.5-flash")
                except Exception as e:
                    log.error("Gemini client init failed: %s", e)
                    model = None
                translated = []
                for t in texts:
                    if not model:
                        translated.append(t)
                        continue
                    try:
                        prompt = (
                            f"Translate the following text from '{src}' to '{tgt}'.\n"
                            "Return only the translated text without extra commentary.\n"
                            "If the source language is 'auto', detect it first.\n\n" + t
                        )
                        resp = model.generate_content(prompt)
                        out = getattr(resp, "text", None) or t
                        translated.append(out.strip())
                    except Exception as e:
                        log.error("Gemini translate failed: %s", e)
                        translated.append(t)
    elif mode == "mymemory":
        # Free, no-key service; rate-limited. Use per-text calls.
        import requests
        translated = []
        for t in texts:
            if not t:
                translated.append("")
                continue
            try:
                pair = f"{src if src != 'auto' else 'en'}|{tgt}"
                r = requests.get(
                    "https://api.mymemory.translated.net/get",
                    params={"q": t, "langpair": pair},
                    timeout=10,
                )
                r.raise_for_status()
                data = r.json()
                out = (
                    (data.get("responseData") or {}).get("translatedText")
                    or t
                )
                translated.append(out)
            except Exception as e:
                log.warning("MyMemory failed: %s", e)
                translated.append(t)
    elif mode == "deepl":
        from os import getenv
        import requests

        key = getenv("DEEPL_API_KEY")
        if not key:
            log.warning("DEEPL_API_KEY missing. Returning passthrough text.")
            translated = texts
        else:
            url = "https://api-free.deepl.com/v2/translate"
            translated = []
            for t in texts:
                try:
                    r = requests.post(url, data={"auth_key": key, "text": t, "target_lang": tgt.upper()})
                    r.raise_for_status()
                    translated.append(r.json()["translations"][0]["text"])
                except Exception as e:
                    log.error("DeepL translate failed: %s", e)
                    translated.append(t)
    else:
        translated = texts

    out: List[Segment] = []
    for s, tt in zip(segments, translated):
        # Preserve original text in `text`, store translation in `text_translated`
        out.append(Segment(s.start, s.end, s.text, text_translated=tt))
    return out
