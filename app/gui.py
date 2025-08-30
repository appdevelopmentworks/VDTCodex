from __future__ import annotations

import sys
from pathlib import Path

import logging
from logging.handlers import RotatingFileHandler
import yaml
from PySide6.QtWidgets import QApplication

from app.ui.main_window import MainWindow


def load_config(config_path: Path) -> dict:
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    return {}


def _setup_logging_gui(cfg: dict) -> None:
    log_dir = Path(cfg.get("runtime", {}).get("log_dir", "./logs"))
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "app.log"
    file_handler = RotatingFileHandler(log_path, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8")
    stream_handler = logging.StreamHandler()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[file_handler, stream_handler],
    )


def main() -> None:
    app = QApplication(sys.argv)
    cfg_path = Path("config.yaml")
    cfg = load_config(cfg_path)
    _setup_logging_gui(cfg)
    win = MainWindow(cfg, config_path=cfg_path)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
