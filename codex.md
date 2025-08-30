# VDTO 開発者向け Codex

本書は、YouTube 吹き替え・翻訳デスクトップアプリ（VDTO）の開発をすぐに開始できるよう、/docs の要求定義・技術仕様を踏まえて環境構築・実行・ビルド手順をまとめた開発者向けガイドです。

## 概要
- 目的: YouTube 動画の音声を文字起こし→翻訳→TTS で吹き替えし、映像と合成した `dubbed_<lang>.mp4` 等を生成。
- 主要成果物: `dubbed_<lang>.mp4`, `dubbed_<lang>.mp3`, `transcript_original.md`, `transcript_<lang>.md`。
- 参考資料: `docs/requirements.md`（要求定義）/ `docs/tech-spec.md`（技術仕様）。

## リポジトリ構成（計画）
```
app/
  main.py
  ui/
  core/
    download.py      # yt-dlp ラッパ
    demux.py         # ffmpeg 分離
    stt.py           # faster-whisper
    translate.py     # argos/google/deepl 抽象化
    tts_voicevox.py  # VOICEVOX HTTP クライアント
    mux.py           # 合成/整音
    subtitles.py     # SRT/VTT 生成
    pipeline.py      # ジョブ管理（再実行/キャッシュ）
  bin/               # ffmpeg/yt-dlp 同梱想定（配布時）
  models/            # whisper/argos 等（任意）
  work/              # 中間成果物
  output/            # 最終成果物
  config.yaml
```

## 開発環境要件
- OS: Windows 10/11（x64）推奨。macOS は将来対応。
- Python: 3.10 以上（3.11 でも可）。
- 外部バイナリ: FFmpeg（実行時に必要）、VOICEVOX ENGINE（TTS 用、ローカル起動）。

## Python 依存関係
`docs/tech-spec.md` に基づく最小セット:
```
PySide6
yt-dlp
ffmpeg-python
faster-whisper
argostranslate
requests
pydub
soundfile
python-dotenv
pyyaml
```
（開発時に linter/formatter を使うなら `ruff`, `black` などを追加）

## 初期セットアップ（Windows）
1) 仮想環境
```
py -3.11 -m venv .venv
. .venv\Scripts\activate
python -m pip install -U pip
```
2) 依存インストール（requirements.txt あり）
```
pip install -r requirements.txt
```
3) FFmpeg の導入（いずれか）
- winget: `winget install Gyan.FFmpeg` もしくは `winget install BtbN.FFmpeg` 
- choco: `choco install ffmpeg` 
- 直接配置: `ffmpeg.exe` を PATH に通すか `app/bin/ffmpeg.exe` に配置
4) VOICEVOX ENGINE の導入
- 公式配布からインストールし、ローカルで起動（既定 `http://127.0.0.1:50021`）。
- 動作確認: `GET http://127.0.0.1:50021/version` が 200 を返すこと。
5) Argos Translate モデル（例: 英→日）
```
python - << 'PY'
import argostranslate.package, argostranslate.translate
# 英→日のモデル例（他言語は適宜変更）
available = argostranslate.package.get_available_packages()
pkg = next(p for p in available if p.from_code=="en" and p.to_code=="ja")
argostranslate.package.install_from_path(pkg.download())
print("Installed:", pkg)
PY
```

## 設定ファイル
`config.yaml`（例）
```
voicevox:
  host: "127.0.0.1"
  port: 50021
  speaker_id: 1
  speed: 1.0
  pitch: 0.0

stt:
  model_size: "small"
  device: "cpu"
  compute_type: "int8"
  chunk_minutes: 10
  vad: true

translate:
  mode: "argos"      # argos | google | deepl
  source_lang: "auto"
  target_lang: "ja"

io:
  work_dir: "./work"
  out_dir: "./output"
  keep_intermediate: true
```
`.env`（クラウド翻訳を使う場合）
```
GOOGLE_API_KEY=
DEEPL_API_KEY=
```

## 実行方法（開発）
- 事前に VOICEVOX ENGINE を起動。
- `work/` と `output/` ディレクトリを作成。
- 実装後に以下のような CLI/GUI を想定。
```
python app/main.py \
  --url "<YouTube URL>" \
  --target-lang ja \
  --translate-mode argos \
  --speaker-id 1 \
  [--force] [--skip-download]
```
GUI 起動は `python app/main.py --gui` または `python -m app.gui`。

### 設定の保存/読み込み（GUI）
- Main タブ下部の「設定を保存」で現在のパラメータを `config.yaml` に保存
- 「設定を読み込み」で `config.yaml` を読み直して GUI に反映
- Google/DeepL の API キーは設定ファイルには保存されません（環境変数でのみ扱います）

Main タブの主な項目
- 入力言語（source_lang）: `auto` または `en`/`ja` などの言語コード
- 出力言語（target_lang）: 例 `ja`/`en`/`es`
- 翻訳モード: `argos`/`google`/`deepl`

### Argos モデルの確認/導入（GUI）
- Main タブの「Argosモデル 確認/導入」を押すと、現在の入力/出力言語に対応する Argos モデルの有無を確認し、未導入なら自動導入を試みます。
- 入力言語が `auto` の場合は、出力言語に対応するモデルの中から利用可能なものを自動選択して導入します。
- ネットワーク環境や対象言語の対応状況により導入が失敗することがあります。その場合はコンソール/Runタブのログを確認してください。

### Run タブの操作（GUI）
- 強制再実行: 「強制再実行（キャッシュ無視）」にチェックして「開始」
- クリーン（中間削除）: 「クリーン（中間削除）」ボタンで `work/` の中間生成物を削除
  - 「ダウンロード済みを残す」チェックがONのとき `work/input.mp4` は残します

## 技術ハイライト（仕様抜粋）
- STT: faster-whisper（CPU / int8 / VAD あり、長尺は 8–12 分チャンク）。
- 翻訳: Argos（既定）/ Google / DeepL（抽象化層で切替）。
- TTS: VOICEVOX ENGINE（`/audio_query` → `/synthesis`）。
- 尺合わせ: セグメント長に対して speed 再合成＋±150ms は無音で調整。
- 合成: FFmpeg の `copy` を優先、`loudnorm` で音量正規化。

## テスト計画（開発時の指針）
- 単体: `download`, `demux`, `stt`, `translate`, `tts`, `mux` を固定 I/O で検証。
- 結合: 3分/10分サンプルで E2E、同期ズレ ≤ 300ms を確認。
- 回帰: 例外系（VOICEVOX 未起動、API キー未設定、容量不足）。

## ビルド/配布
```
pyinstaller app/main.py -n yt_dubber --onefile \
  --add-data bin/ffmpeg.exe;bin --add-data bin/yt-dlp.exe;bin
```
- `bin/` に ffmpeg/yt-dlp を配置。VOICEVOX ENGINE は別インストール or 起動バッチ同梱。

## よくあるトラブル
- VOICEVOX 未起動: `/version` が応答しない → 起動後に再実行。
- FFmpeg 未導入: `ffmpeg` コマンドが見つからない → winget/choco で導入。
- Argos モデル未導入: 翻訳結果が空 → 言語ペアをインストール。

## 開発タスクの初期 TODO（案）
- `core/` 各モジュールのスケルトン実装と I/O テスト。
- `pipeline.py` のキャッシュ/リトライ制御。
- PySide6 GUI の画面モック（4 タブ：Main/Audio/STT/Run）。
- ログ設計（ローテーション、INFO/ERROR、ユーザー向け要約）。
- `config.yaml` 読み込みと `.env` の統合。

---
- 法務/注意: YouTube 利用規約と著作権を厳守。権利者の許諾があるコンテンツのみ処理してください。VOICEVOX キャラクターの利用条件にも従ってください。
