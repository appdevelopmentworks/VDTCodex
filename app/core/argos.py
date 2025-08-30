from __future__ import annotations

import logging
from typing import Optional, Tuple


log = logging.getLogger(__name__)


def _get_installed_langs():
    import argostranslate.translate as argos_tr

    return argos_tr.get_installed_languages()


def _find_installed_pair(src: str, tgt: str) -> bool:
    try:
        installed = _get_installed_langs()
        to_lang = next((l for l in installed if getattr(l, "code", None) == tgt), None)
        if not to_lang:
            return False
        if src == "auto":
            for from_lang in installed:
                try:
                    _ = from_lang.get_translation(to_lang)
                    return True
                except Exception:
                    continue
            return False
        from_lang = next((l for l in installed if getattr(l, "code", None) == src), None)
        if not from_lang:
            return False
        try:
            _ = from_lang.get_translation(to_lang)
            return True
        except Exception:
            return False
    except Exception:
        return False


def _find_available_package(src: str, tgt: str):
    import argostranslate.package as argos_pkg

    available = argos_pkg.get_available_packages()
    if src != "auto":
        return next((p for p in available if p.from_code == src and p.to_code == tgt), None)
    # auto の場合は to_code が一致する最初のもの
    return next((p for p in available if p.to_code == tgt), None)


def ensure_argos_pair(src: str, tgt: str) -> Tuple[bool, str]:
    """Argos Translate の言語ペア（src→tgt）を確認し、未導入なら導入を試みる。

    戻り値: (成功可否, メッセージ)
    """
    try:
        if _find_installed_pair(src, tgt):
            return True, f"Argosモデルは導入済みです: {src}→{tgt}"

        import argostranslate.package as argos_pkg

        pkg = _find_available_package(src, tgt)
        if not pkg:
            return False, f"利用可能な Argos モデルが見つかりませんでした: {src}→{tgt}"
        log.info("Argosモデルをダウンロードします: %s→%s (%s)", pkg.from_code, pkg.to_code, pkg)
        path = pkg.download()
        argos_pkg.install_from_path(path)

        # 導入後に確認
        if _find_installed_pair(src, tgt):
            return True, f"Argosモデルを導入しました: {pkg.from_code}→{pkg.to_code}"
        return False, "Argosモデルの導入確認に失敗しました。"
    except Exception as e:
        log.error("Argosモデル導入エラー: %s", e)
        return False, f"Argosモデルの導入に失敗しました: {e}"

