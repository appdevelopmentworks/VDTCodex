from __future__ import annotations

import traceback
from typing import Dict, Callable

from PySide6.QtCore import QObject, QThread, Signal

from app.core.pipeline import run_job


class PipelineWorker(QThread):
    finished_ok = Signal(dict)
    failed = Signal(str)
    progress = Signal(str, float, str)  # step, percent, message

    def __init__(self, url: str, cfg: dict, skip_download: bool = False, force: bool = False) -> None:
        super().__init__()
        self.url = url
        self.cfg = cfg
        self.skip_download = skip_download
        self.force = force

    def run(self) -> None:  # type: ignore[override]
        try:
            def _cb(step: str, percent: float, message: str) -> None:
                # emit from worker thread to UI
                self.progress.emit(step, percent, message)

            outputs: Dict[str, object] = run_job(
                self.url,
                self.cfg,
                skip_download=self.skip_download,
                force=self.force,
                progress_cb=_cb,
            )
            self.finished_ok.emit({k: str(v) for k, v in outputs.items()})
        except Exception:
            self.failed.emit(traceback.format_exc())
