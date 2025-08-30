from __future__ import annotations

from pathlib import Path
import yaml

import logging
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QTabWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QSpinBox,
    QDoubleSpinBox,
    QCheckBox,
    QPushButton,
    QTextEdit,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
    QLabel,
    QFileDialog,
    QMessageBox,
)

from app.ui.worker import PipelineWorker
from app.ui.logging_bridge import LogEmitter, QtLogHandler


class MainWindow(QMainWindow):
    def __init__(self, cfg: dict, config_path: Path | None = None) -> None:
        super().__init__()
        self.setWindowTitle("VDTO - YouTube 吹き替え & 翻訳")
        self.resize(900, 640)
        self._cfg = cfg
        self._config_path = Path(config_path or "config.yaml")

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)

        # Tabs
        self._init_main_tab()
        self._init_audio_tab()
        self._init_stt_tab()
        self._init_transcripts_tab()
        self._init_subtitles_tab()
        self._init_segments_tab()
        self._init_run_tab()

        self._apply_cfg_to_ui()

        # ログブリッジ設定（GUIへ転送）
        self._setup_logging_bridge()
        # 起動時に話者一覧を取得（失敗しても致命的ではない）
        try:
            self._fetch_speakers()
        except Exception:
            pass

    # --- Tabs ---
    def _init_main_tab(self) -> None:
        w = QWidget()
        lay = QFormLayout(w)
        self.le_url = QLineEdit()
        self.le_workdir = QLineEdit()
        self.le_outdir = QLineEdit()
        btn_browse = QPushButton("参照...")
        btn_browse.clicked.connect(self._browse_out_dir)
        out_row = QHBoxLayout()
        out_row.addWidget(self.le_outdir)
        out_row.addWidget(btn_browse)
        wrow = QHBoxLayout()
        btn_browse_w = QPushButton("参照...")
        btn_browse_w.clicked.connect(self._browse_work_dir)
        wrow.addWidget(self.le_workdir)
        wrow.addWidget(btn_browse_w)

        self.cb_mode = QComboBox()
        self.cb_mode.addItems(["argos", "google", "deepl", "groq", "gemini", "mymemory"]) 
        self.le_src = QLineEdit()
        self.le_src.setPlaceholderText("入力言語（例: en, ja, auto）")
        self.le_tgt = QLineEdit()
        self.le_tgt.setPlaceholderText("出力言語（例: ja, en, es）")
        self.le_dl_fmt = QLineEdit()
        self.le_dl_fmt.setPlaceholderText('yt-dlp format 例: bestvideo*+bestaudio/best')
        self.ck_subs = QCheckBox("字幕（SRT/VTT）を出力する")
        self.ck_subs.setChecked(False)
        # API キー（任意）
        self.le_google = QLineEdit()
        self.le_google.setPlaceholderText("Google API Key（任意）")
        self.le_deepl = QLineEdit()
        self.le_deepl.setPlaceholderText("DeepL API Key（任意）")
        self.le_gemini = QLineEdit()
        self.le_gemini.setPlaceholderText("Gemini API Key（任意）")
        self.le_groq = QLineEdit()
        self.le_groq.setPlaceholderText("Groq API Key（任意）")

        lay.addRow("YouTube URL", self.le_url)
        lay.addRow("ワークフォルダ", wrow)
        lay.addRow("出力フォルダ", out_row)
        lay.addRow("翻訳モード", self.cb_mode)
        lay.addRow("入力言語", self.le_src)
        lay.addRow("出力言語", self.le_tgt)
        lay.addRow("DL フォーマット", self.le_dl_fmt)
        lay.addRow("字幕出力", self.ck_subs)
        lay.addRow("Google API Key", self.le_google)
        lay.addRow("DeepL API Key", self.le_deepl)
        lay.addRow("Gemini API Key", self.le_gemini)
        lay.addRow("Groq API Key", self.le_groq)

        # 設定 保存/読込 ボタン
        row_btn = QHBoxLayout()
        self.btn_save_cfg = QPushButton("設定を保存")
        self.btn_load_cfg = QPushButton("設定を読み込み")
        self.btn_argos = QPushButton("Argosモデル 確認/導入")
        self.btn_save_cfg.clicked.connect(self._on_save_config)
        self.btn_load_cfg.clicked.connect(self._on_load_config)
        self.btn_argos.clicked.connect(self._on_argos_install)
        row_btn.addWidget(self.btn_save_cfg)
        row_btn.addWidget(self.btn_load_cfg)
        row_btn.addWidget(self.btn_argos)
        row_btn.addStretch(1)
        lay.addRow("設定", row_btn)

        self.tabs.addTab(w, "Main")

    def _init_audio_tab(self) -> None:
        w = QWidget()
        form = QFormLayout(w)
        # VOICEVOX 接続設定
        self.le_vv_host = QLineEdit()
        self.le_vv_host.setPlaceholderText("127.0.0.1")
        self.sp_vv_port = QSpinBox()
        self.sp_vv_port.setRange(1, 65535)
        self.sp_vv_port.setValue(50021)
        host_row = QHBoxLayout()
        host_row.addWidget(self.le_vv_host)
        host_row.addWidget(QLabel(":"))
        host_row.addWidget(self.sp_vv_port)
        self.btn_vv_ping = QPushButton("接続テスト")
        self.btn_vv_ping.clicked.connect(self._ping_voicevox)
        host_row.addWidget(self.btn_vv_ping)
        self.sp_speaker = QSpinBox()
        self.sp_speaker.setRange(0, 9999)
        # 話者一覧（任意取得）
        self.cb_speakers = QComboBox()
        self.cb_speakers.setEditable(False)
        self.le_spk_filter = QLineEdit()
        self.le_spk_filter.setPlaceholderText("検索（名前/スタイル/ID）")
        self.le_spk_filter.textChanged.connect(self._apply_speaker_filter)
        self.btn_fetch_speakers = QPushButton("話者一覧を取得")
        self.btn_fetch_speakers.clicked.connect(self._fetch_speakers)
        self.ds_speed = QDoubleSpinBox()
        self.ds_speed.setRange(0.25, 2.0)
        self.ds_speed.setSingleStep(0.05)
        self.ds_speed.setValue(1.5)
        self.ds_pitch = QDoubleSpinBox()
        self.ds_pitch.setRange(-1.0, 1.0)
        self.ds_pitch.setSingleStep(0.1)
        self.ds_pitch.setValue(0.0)

        form.addRow("VOICEVOX 接続", host_row)
        form.addRow("VOICEVOX 話者ID", self.sp_speaker)
        form.addRow("話者（取得時）", self.cb_speakers)
        # フィルタと再取得ボタンを横並びに
        sp_row = QHBoxLayout()
        sp_row.addWidget(self.le_spk_filter)
        sp_row.addWidget(self.btn_fetch_speakers)
        form.addRow("検索/更新", sp_row)
        form.addRow("速度", self.ds_speed)
        form.addRow("ピッチ", self.ds_pitch)
        self.ck_align = QCheckBox("尺合わせ（セグメント長に合わせる）")
        self.ck_align.setChecked(True)
        form.addRow(" ", self.ck_align)
        self.tabs.addTab(w, "Audio")
        # スピンボックス変更時にコンボを同期
        def _on_spin_changed(val: int) -> None:
            try:
                for i in range(self.cb_speakers.count()):
                    sid = self.cb_speakers.itemData(i)
                    if sid is not None and int(sid) == int(val):
                        if self.cb_speakers.currentIndex() != i:
                            self.cb_speakers.setCurrentIndex(i)
                        break
            except Exception:
                pass
        self.sp_speaker.valueChanged.connect(_on_spin_changed)

    def _init_stt_tab(self) -> None:
        w = QWidget()
        form = QFormLayout(w)
        self.cb_model = QComboBox()
        self.cb_model.addItems(["tiny", "base", "small", "medium", "large-v2"])  # 目安
        self.cb_compute = QComboBox()
        self.cb_compute.addItems(["int8", "int8_float16", "float32"])  # faster-whisper compute_type
        self.sp_chunk = QSpinBox()
        self.sp_chunk.setRange(1, 60)
        self.sp_chunk.setValue(10)
        self.ck_vad = QCheckBox("VAD フィルタを有効化")
        self.ck_vad.setChecked(True)

        form.addRow("モデルサイズ", self.cb_model)
        form.addRow("compute_type", self.cb_compute)
        form.addRow("チャンク（分）", self.sp_chunk)
        form.addRow(" ", self.ck_vad)
        self.tabs.addTab(w, "STT")

    def _init_run_tab(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.btn_start = QPushButton("開始")
        self.btn_start.clicked.connect(self._on_start)
        self.btn_skip_dl = QCheckBox("ダウンロードをスキップ（既存 input.mp4 使用）")
        self.ck_force = QCheckBox("強制再実行（キャッシュ無視）")
        self.ck_preview = QCheckBox("プレビュー圧縮MP4を作成")
        row.addWidget(self.btn_start)
        row.addWidget(self.btn_skip_dl)
        row.addWidget(self.ck_force)
        row.addWidget(self.ck_preview)
        row.addStretch(1)
        # Progress
        prow = QHBoxLayout()
        self.lbl_step = QLineEdit()
        self.lbl_step.setReadOnly(True)
        self.lbl_step.setPlaceholderText("進行状況")
        self.pb = QProgressBar()
        self.pb.setRange(0, 100)
        self.pb.setValue(0)
        prow.addWidget(self.lbl_step)
        prow.addWidget(self.pb)
        self.txt_log = QTextEdit()
        self.txt_log.setReadOnly(True)
        # Clean row
        row2 = QHBoxLayout()
        self.btn_clean = QPushButton("クリーン（中間削除）")
        self.btn_clean.clicked.connect(self._on_clean)
        self.ck_preserve_dl = QCheckBox("ダウンロード済みを残す")
        self.ck_preserve_dl.setChecked(True)
        row2.addWidget(self.btn_clean)
        row2.addWidget(self.ck_preserve_dl)
        row2.addStretch(1)
        # Output clear row
        row3 = QHBoxLayout()
        self.ck_clear_texts = QCheckBox("テキスト/字幕も削除（md/SRT/VTT）")
        self.ck_clear_all_langs = QCheckBox("全言語の出力を対象")
        self.btn_clear_out = QPushButton("出力をクリア（MP4/MP3）")
        self.btn_clear_out.clicked.connect(self._on_clear_outputs)
        row3.addWidget(self.ck_clear_texts)
        row3.addWidget(self.ck_clear_all_langs)
        row3.addWidget(self.btn_clear_out)
        row3.addStretch(1)
        lay.addLayout(row)
        lay.addLayout(prow)
        lay.addLayout(row2)
        lay.addLayout(row3)
        lay.addWidget(self.txt_log)
        self.tabs.addTab(w, "Run")

    def _init_transcripts_tab(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        # Controls row
        row = QHBoxLayout()
        self.btn_refresh_tx = QPushButton("再読込")
        self.btn_refresh_tx.clicked.connect(self._refresh_transcripts)
        row.addWidget(self.btn_refresh_tx)
        row.addStretch(1)

        # Editors
        self.txt_orig = QTextEdit()
        self.txt_orig.setReadOnly(True)
        self.txt_orig.setPlaceholderText("原文テキスト（transcript_original.md）")
        self.txt_trans = QTextEdit()
        self.txt_trans.setReadOnly(True)
        self.txt_trans.setPlaceholderText("翻訳テキスト（transcript_<lang>.md）")

        # Layout
        split = QHBoxLayout()
        col1 = QVBoxLayout()
        col2 = QVBoxLayout()
        col1.addWidget(self.txt_orig)
        col2.addWidget(self.txt_trans)
        split.addLayout(col1)
        split.addLayout(col2)

        lay.addLayout(row)
        lay.addLayout(split)
        self.tabs.addTab(w, "Transcripts")

    def _setup_logging_bridge(self) -> None:
        self._log_emitter = LogEmitter()
        self._log_handler = QtLogHandler(self._log_emitter)
        self._log_handler.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        self._log_handler.setFormatter(fmt)
        root = logging.getLogger()
        root.addHandler(self._log_handler)
        root.setLevel(logging.INFO)
        self._log_emitter.message.connect(self._on_log_message)

    # --- Logic ---
    def _apply_cfg_to_ui(self) -> None:
        io = self._cfg.get("io", {})
        tr = self._cfg.get("translate", {})
        vv = self._cfg.get("voicevox", {})
        stt = self._cfg.get("stt", {})
        subs = self._cfg.get("subs", {})
        audio = self._cfg.get("audio", {})
        dl = self._cfg.get("download", {})

        self.le_workdir.setText(str(io.get("work_dir", "./work")))
        self.le_outdir.setText(str(io.get("out_dir", "./output")))
        self.cb_mode.setCurrentText(tr.get("mode", "argos"))
        self.le_src.setText(tr.get("source_lang", "auto"))
        self.le_tgt.setText(tr.get("target_lang", "ja"))
        self.le_dl_fmt.setText(dl.get("format", "bestvideo*+bestaudio/best"))
        self.ck_subs.setChecked(bool(subs.get("enabled", False)))
        self.sp_speaker.setValue(int(vv.get("speaker_id", 1)))
        self.le_vv_host.setText(str(vv.get("host", "127.0.0.1")))
        try:
            self.sp_vv_port.setValue(int(vv.get("port", 50021)))
        except Exception:
            self.sp_vv_port.setValue(50021)
        self.ds_speed.setValue(float(vv.get("speed", 1.5)))
        self.ds_pitch.setValue(float(vv.get("pitch", 0.0)))
        self.ck_align.setChecked(bool(audio.get("align", True)))
        self.cb_model.setCurrentText(stt.get("model_size", "medium"))
        self.cb_compute.setCurrentText(stt.get("compute_type", "int8"))
        self.sp_chunk.setValue(int(stt.get("chunk_minutes", 10)))
        self.ck_vad.setChecked(bool(stt.get("vad", True)))
        # preview checkbox
        out_cfg = self._cfg.get("output", {})
        prev = out_cfg.get("preview", {})
        if hasattr(self, "ck_preview"):
            self.ck_preview.setChecked(bool(prev.get("enabled", False)))

    def _gather_cfg(self) -> dict:
        cfg = self._cfg.copy()
        io = cfg.setdefault("io", {})
        io["work_dir"] = self.le_workdir.text().strip() or "./work"
        io["out_dir"] = self.le_outdir.text().strip() or "./output"
        cfg.setdefault("translate", {})["mode"] = self.cb_mode.currentText()
        cfg["translate"]["source_lang"] = self.le_src.text().strip() or "auto"
        cfg["translate"]["target_lang"] = self.le_tgt.text().strip() or "ja"
        cfg.setdefault("download", {})["format"] = self.le_dl_fmt.text().strip() or "bestvideo*+bestaudio/best"
        cfg.setdefault("subs", {})["enabled"] = bool(self.ck_subs.isChecked())
        # preview
        out_cfg = cfg.setdefault("output", {})
        prev = out_cfg.setdefault("preview", {})
        prev["enabled"] = bool(self.ck_preview.isChecked())
        cfg.setdefault("voicevox", {})["speaker_id"] = self.sp_speaker.value()
        cfg["voicevox"]["speed"] = float(self.ds_speed.value())
        cfg["voicevox"]["pitch"] = float(self.ds_pitch.value())
        cfg["voicevox"]["host"] = (self.le_vv_host.text().strip() or "127.0.0.1")
        cfg["voicevox"]["port"] = int(self.sp_vv_port.value())
        cfg.setdefault("audio", {})["align"] = bool(self.ck_align.isChecked())
        cfg.setdefault("stt", {})["model_size"] = self.cb_model.currentText()
        cfg["stt"]["compute_type"] = self.cb_compute.currentText()
        cfg["stt"]["chunk_minutes"] = int(self.sp_chunk.value())
        cfg["stt"]["vad"] = bool(self.ck_vad.isChecked())
        # APIキーは実行時環境に反映（保存はしない）
        import os
        if self.le_google.text().strip():
            os.environ["GOOGLE_API_KEY"] = self.le_google.text().strip()
        if self.le_deepl.text().strip():
            os.environ["DEEPL_API_KEY"] = self.le_deepl.text().strip()
        if getattr(self, "le_gemini", None) and self.le_gemini.text().strip():
            os.environ["GEMINI_API_KEY"] = self.le_gemini.text().strip()
        if getattr(self, "le_groq", None) and self.le_groq.text().strip():
            os.environ["GROQ_API_KEY"] = self.le_groq.text().strip()
        return cfg

    # --- 設定の保存/読み込み ---
    def _on_save_config(self) -> None:
        try:
            cfg = self._gather_cfg()
            # APIキーは保存しない（環境変数のみ）
            with self._config_path.open("w", encoding="utf-8") as f:
                yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)
            QMessageBox.information(self, "保存完了", f"設定を保存しました: {self._config_path}")
            # 内部基準も更新
            self._cfg = cfg
        except Exception as e:
            QMessageBox.critical(self, "保存失敗", f"設定の保存に失敗しました:\n{e}")

    def _on_load_config(self) -> None:
        try:
            if not self._config_path.exists():
                QMessageBox.warning(self, "未作成", f"設定ファイルが見つかりません: {self._config_path}")
                return
            with self._config_path.open("r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            self._cfg = cfg
            self._apply_cfg_to_ui()
            QMessageBox.information(self, "読込完了", f"設定を読み込みました: {self._config_path}")
        except Exception as e:
            QMessageBox.critical(self, "読込失敗", f"設定の読み込みに失敗しました:\n{e}")

    def _browse_out_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "出力フォルダを選択", self.le_outdir.text() or ".")
        if d:
            self.le_outdir.setText(d)

    def _browse_work_dir(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "ワークフォルダを選択", self.le_workdir.text() or ".")
        if d:
            self.le_workdir.setText(d)

    def _on_start(self) -> None:
        url = self.le_url.text().strip()
        if not url:
            QMessageBox.warning(self, "URL 必須", "YouTube URL を入力してください。")
            self.tabs.setCurrentIndex(0)
            self.le_url.setFocus()
            return

        cfg = self._gather_cfg()
        out_dir = Path(cfg.get("io", {}).get("out_dir", "./output"))
        out_dir.mkdir(parents=True, exist_ok=True)

        self.txt_log.clear()
        self.txt_log.append("処理を開始しました。しばらくお待ちください…")
        self.btn_start.setEnabled(False)

        self.worker = PipelineWorker(
            url=url,
            cfg=cfg,
            skip_download=self.btn_skip_dl.isChecked(),
            force=self.ck_force.isChecked(),
        )
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished.connect(lambda: self.btn_start.setEnabled(True))
        self.worker.start()

    def _on_clean(self) -> None:
        # 中間生成物を削除
        from app.core.pipeline import clean_intermediate
        try:
            work_dir = Path(self._cfg.get("io", {}).get("work_dir", "./work"))
            work_dir.mkdir(parents=True, exist_ok=True)
            remove_download = not self.ck_preserve_dl.isChecked()
            clean_intermediate(work_dir, remove_download=remove_download)
            self.txt_log.append("中間生成物を削除しました。")
            if remove_download:
                self.txt_log.append("input.mp4 も削除しました。")
        except Exception as e:
            self.txt_log.append(f"クリーン処理でエラー: {e}")

    def _on_clear_outputs(self) -> None:
        try:
            cfg = self._gather_cfg()
            out_dir = Path(cfg.get("io", {}).get("out_dir", "./output"))
            tgt = (cfg.get("translate", {}).get("target_lang", "ja") or "ja").strip()
            texts = bool(self.ck_clear_texts.isChecked()) if hasattr(self, "ck_clear_texts") else False
            all_langs = bool(self.ck_clear_all_langs.isChecked()) if hasattr(self, "ck_clear_all_langs") else False

            files = []
            if all_langs:
                files += list(out_dir.glob("dubbed_*.mp4"))
                files += list(out_dir.glob("dubbed_*.mp3"))
                if texts:
                    files += list(out_dir.glob("transcript_*.md"))
                    files += list(out_dir.glob("subs_*.srt"))
                    files += list(out_dir.glob("subs_*.vtt"))
                    # 原文も削除（全言語対象のときのみ）
                    files += [out_dir / "transcript_original.md"]
            else:
                files += [out_dir / f"dubbed_{tgt}.mp4", out_dir / f"dubbed_{tgt}.mp3"]
                if texts:
                    files += [
                        out_dir / f"transcript_{tgt}.md",
                        out_dir / f"subs_{tgt}.srt",
                        out_dir / f"subs_{tgt}.vtt",
                    ]
            removed = []
            for p in files:
                try:
                    if p.exists():
                        p.unlink()
                        removed.append(str(p))
                except Exception:
                    pass
            if removed:
                self.txt_log.append("出力をクリアしました:\n- " + "\n- ".join(removed))
            else:
                self.txt_log.append("削除対象の MP4/MP3 は見つかりませんでした。")
        except Exception as e:
            self.txt_log.append(f"出力クリアでエラー: {e}")

    def _on_argos_install(self) -> None:
        if self.cb_mode.currentText() != "argos":
            QMessageBox.information(self, "情報", "翻訳モードが Argos のときに使用してください。")
            return
        src = (self.le_src.text().strip() or "auto").lower()
        tgt = (self.le_tgt.text().strip() or "ja").lower()
        if not tgt:
            QMessageBox.warning(self, "未指定", "出力言語（target_lang）を指定してください。")
            return
        self.txt_log.append(f"Argosモデル確認/導入: {src}→{tgt}")
        try:
            from app.core.argos import ensure_argos_pair

            ok, msg = ensure_argos_pair(src, tgt)
            self.txt_log.append(msg)
            if ok:
                QMessageBox.information(self, "完了", msg)
            else:
                QMessageBox.warning(self, "案内", msg + "\n（ネットワーク接続や言語コードをご確認ください）")
        except Exception as e:
            self.txt_log.append(f"Argos導入でエラー: {e}")
            QMessageBox.critical(self, "失敗", f"Argosモデルの導入に失敗しました:\n{e}")

    def _fetch_speakers(self) -> None:
        # VOICEVOX /speakers API にアクセスして選択肢を反映（失敗しても致命的ではない）
        import requests
        # 現在のUI値を使用
        host = self.le_vv_host.text().strip() or self._cfg.get("voicevox", {}).get("host", "127.0.0.1")
        try:
            port = int(self.sp_vv_port.value())
        except Exception:
            port = int(self._cfg.get("voicevox", {}).get("port", 50021))
        url = f"http://{host}:{port}/speakers"
        try:
            r = requests.get(url, timeout=5)
            r.raise_for_status()
            items = r.json()  # [{"name":"四国めたん","styles":[{"id":2,"name":""},..]}]
            # キャッシュへ格納
            self._speakers_cache = []  # type: ignore[attr-defined]
            for sp in items:
                base_name = sp.get("name", "")
                for st in sp.get("styles", []):
                    sid = st.get("id")
                    sname = st.get("name", "")
                    label = f"{base_name} / {sname} ({sid})"
                    self._speakers_cache.append((label, sid))  # type: ignore[attr-defined]
            # フィルタ適用して反映
            self._apply_speaker_filter()
            # 選択があれば sp_speaker を同期
            def on_change(idx: int) -> None:
                sid = self.cb_speakers.itemData(idx)
                if sid is not None:
                    self.sp_speaker.setValue(int(sid))
            self.cb_speakers.currentIndexChanged.connect(on_change)
            # 現在の話者IDに合わせて選択（なければ先頭）
            try:
                current_id = int(self.sp_speaker.value())
                chosen = -1
                for i in range(self.cb_speakers.count()):
                    sid = self.cb_speakers.itemData(i)
                    if sid is not None and int(sid) == current_id:
                        chosen = i
                        break
                if chosen >= 0:
                    self.cb_speakers.setCurrentIndex(chosen)
                elif self.cb_speakers.count() > 0:
                    self.cb_speakers.setCurrentIndex(0)
            except Exception:
                pass
        except Exception as e:
            QMessageBox.warning(self, "話者取得失敗", f"/speakers の取得に失敗しました: {e}")

    def _apply_speaker_filter(self) -> None:
        # キャッシュからフィルタしてコンボに反映
        cache = getattr(self, "_speakers_cache", [])
        q = (self.le_spk_filter.text() or "").strip().lower()
        self.cb_speakers.blockSignals(True)
        self.cb_speakers.clear()
        for label, sid in cache:
            s = str(label).lower()
            sid_str = str(sid).lower()
            if not q or (q in s) or (q in sid_str):
                self.cb_speakers.addItem(label, sid)
        self.cb_speakers.blockSignals(False)

    def _ping_voicevox(self) -> None:
        # /version へ簡易アクセス
        import requests
        host = self.le_vv_host.text().strip() or "127.0.0.1"
        port = int(self.sp_vv_port.value())
        url = f"http://{host}:{port}/version"
        try:
            r = requests.get(url, timeout=3)
            r.raise_for_status()
            QMessageBox.information(self, "接続OK", f"VOICEVOX ENGINE: {r.text}")
        except Exception as e:
            QMessageBox.warning(self, "接続失敗", f"VOICEVOX ENGINE に接続できません:\n{e}\nURL: {url}")

    def _on_finished(self, outputs: dict) -> None:
        self.txt_log.append("\n完了しました。出力ファイル:")
        for k, v in outputs.items():
            self.txt_log.append(f"- {k}: {v}")
        # 生成後にトランスクリプトを再読込
        try:
            self._refresh_transcripts()
        except Exception:
            pass
        # 字幕/セグメントも再読込
        try:
            self._refresh_subtitles()
        except Exception:
            pass
        try:
            self._refresh_segments()
        except Exception:
            pass

    def _on_failed(self, err: str) -> None:
        self.txt_log.append("\nエラーが発生しました:\n" + err)
        QMessageBox.critical(self, "エラー", "処理に失敗しました。ログを確認してください。")

    def _on_log_message(self, text: str) -> None:
        # ログメッセージを Run タブに反映
        if hasattr(self, "txt_log") and self.txt_log is not None:
            self.txt_log.append(text)

    def _on_progress(self, step: str, percent: float, message: str) -> None:
        # 粗い進捗（ステップごと）をUIに反映
        if hasattr(self, "pb") and self.pb is not None:
            self.pb.setValue(int(percent))
        if hasattr(self, "lbl_step") and self.lbl_step is not None:
            self.lbl_step.setText(f"{step}: {message}")
        if hasattr(self, "txt_log") and self.txt_log is not None:
            self.txt_log.append(f"[PROGRESS] {step} {percent:.0f}% - {message}")

    # --- Transcripts helpers ---
    def _refresh_transcripts(self) -> None:
        try:
            # Use current UI values to resolve paths
            cfg = self._gather_cfg()
            out_dir = Path(cfg.get("io", {}).get("out_dir", "./output"))
            tgt = (cfg.get("translate", {}).get("target_lang", "ja") or "ja").strip()

            p_orig = out_dir / "transcript_original.md"
            p_tr = out_dir / f"transcript_{tgt}.md"

            if p_orig.exists():
                self.txt_orig.setPlainText(p_orig.read_text(encoding="utf-8", errors="ignore"))
            else:
                self.txt_orig.setPlainText("（transcript_original.md が見つかりません）")

            if p_tr.exists():
                self.txt_trans.setPlainText(p_tr.read_text(encoding="utf-8", errors="ignore"))
            else:
                self.txt_trans.setPlainText(f"（transcript_{tgt}.md が見つかりません）")
        except Exception as e:
            # Show simple message in the text areas if refresh fails
            if hasattr(self, "txt_orig") and self.txt_orig is not None:
                self.txt_orig.setPlainText(f"読込失敗: {e}")
            if hasattr(self, "txt_trans") and self.txt_trans is not None:
                self.txt_trans.setPlainText(f"読込失敗: {e}")

    # --- Subtitles tab ---
    def _init_subtitles_tab(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        # Controls row
        row = QHBoxLayout()
        self.btn_refresh_subs = QPushButton("再読込")
        self.btn_refresh_subs.clicked.connect(self._refresh_subtitles)
        row.addWidget(self.btn_refresh_subs)
        row.addStretch(1)
        # Editors
        self.txt_srt = QTextEdit()
        self.txt_srt.setReadOnly(True)
        self.txt_srt.setPlaceholderText("SRT（subs_<lang>.srt）")
        self.txt_vtt = QTextEdit()
        self.txt_vtt.setReadOnly(True)
        self.txt_vtt.setPlaceholderText("VTT（subs_<lang>.vtt）")
        split = QHBoxLayout()
        col1 = QVBoxLayout()
        col2 = QVBoxLayout()
        col1.addWidget(self.txt_srt)
        col2.addWidget(self.txt_vtt)
        split.addLayout(col1)
        split.addLayout(col2)
        lay.addLayout(row)
        lay.addLayout(split)
        self.tabs.addTab(w, "Subtitles")

    def _refresh_subtitles(self) -> None:
        try:
            cfg = self._gather_cfg()
            out_dir = Path(cfg.get("io", {}).get("out_dir", "./output"))
            tgt = (cfg.get("translate", {}).get("target_lang", "ja") or "ja").strip()
            p_srt = out_dir / f"subs_{tgt}.srt"
            p_vtt = out_dir / f"subs_{tgt}.vtt"
            if p_srt.exists():
                self.txt_srt.setPlainText(p_srt.read_text(encoding="utf-8", errors="ignore"))
            else:
                self.txt_srt.setPlainText(f"（subs_{tgt}.srt が見つかりません）")
            if p_vtt.exists():
                self.txt_vtt.setPlainText(p_vtt.read_text(encoding="utf-8", errors="ignore"))
            else:
                self.txt_vtt.setPlainText(f"（subs_{tgt}.vtt が見つかりません）")
        except Exception as e:
            if hasattr(self, "txt_srt") and self.txt_srt is not None:
                self.txt_srt.setPlainText(f"読込失敗: {e}")
            if hasattr(self, "txt_vtt") and self.txt_vtt is not None:
                self.txt_vtt.setPlainText(f"読込失敗: {e}")

    # --- Segments tab ---
    def _init_segments_tab(self) -> None:
        w = QWidget()
        lay = QVBoxLayout(w)
        row = QHBoxLayout()
        self.btn_refresh_seg = QPushButton("再読込")
        self.btn_refresh_seg.clicked.connect(self._refresh_segments)
        row.addWidget(self.btn_refresh_seg)
        row.addStretch(1)
        self.tbl_segments = QTableWidget(0, 5)
        self.tbl_segments.setHorizontalHeaderLabels(["#", "start", "end", "text", "text_translated"])
        self.tbl_segments.horizontalHeader().setStretchLastSection(True)
        lay.addLayout(row)
        lay.addWidget(self.tbl_segments)
        self.tabs.addTab(w, "Segments")

    def _refresh_segments(self) -> None:
        try:
            cfg = self._gather_cfg()
            work_dir = Path(cfg.get("io", {}).get("work_dir", "./work"))
            p = work_dir / "segments_translated.json"
            import json
            rows = []
            if p.exists():
                data = json.loads(p.read_text(encoding="utf-8"))
                for i, d in enumerate(data):
                    rows.append((i + 1, d.get("start"), d.get("end"), d.get("text", ""), d.get("text_translated") or ""))
            self.tbl_segments.setRowCount(len(rows))
            for r, (idx, st, ed, tx, tt) in enumerate(rows):
                self.tbl_segments.setItem(r, 0, QTableWidgetItem(str(idx)))
                self.tbl_segments.setItem(r, 1, QTableWidgetItem(f"{st:.2f}" if isinstance(st, (int, float)) else str(st)))
                self.tbl_segments.setItem(r, 2, QTableWidgetItem(f"{ed:.2f}" if isinstance(ed, (int, float)) else str(ed)))
                self.tbl_segments.setItem(r, 3, QTableWidgetItem(tx))
                self.tbl_segments.setItem(r, 4, QTableWidgetItem(tt))
            self.tbl_segments.resizeColumnsToContents()
        except Exception as e:
            QMessageBox.warning(self, "読込失敗", f"segments_translated.json の読込に失敗しました:\n{e}")
