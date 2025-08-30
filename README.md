# VDTO — YouTube 吹き替え・翻訳アプリ（開発用）

YouTube 動画を「音声→文字起こし→翻訳→TTS 吹き替え→映像と合成」して、多言語化を支援するデスクトップアプリです。GUI/CLI の両方に対応します。

## クイックスタート（最短）
- 1) Python 3.10+ を用意（Windows 推奨）
- 2) FFmpeg をインストールして PATH に追加
- 3) VOICEVOX ENGINE を起動（http://127.0.0.1:50021）
- 4) 仮想環境を作成・有効化し依存を入れる
  - `py -3.12 -m venv .venv && .\.venv\Scripts\Activate.ps1`
  - `python -m pip install -U pip && pip install -r requirements.txt`
- 5) GUI で実行
  - `python -m app.main --gui`
  - Main タブ: 翻訳モード=groq（既定）、出力言語=ja
  - Run タブ: 「ダウンロードをスキップ」（既存 input.mp4 がある場合）、必要なら「強制再実行」→ 開始

CLI 例（既存 input.mp4 を使用して翻訳→吹き替え、Groq 使用）
```
python -m app.main --url "placeholder" --translate-mode groq --target-lang ja --skip-download --force
```

---

## 必要環境
- Windows 10/11 推奨（macOS/WSL は将来対応）
- Python 3.10+（3.12 動作可）
- FFmpeg（`ffmpeg` コマンドが使えること）
- VOICEVOX ENGINE（ローカル起動、既定 `http://127.0.0.1:50021`）

補足: CLI は `.env` を自動読込します（任意の API キー設定用）。

## インストール（詳細）
1) 仮想環境（例: Windows PowerShell, Python 3.12）
```
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
```
2) 依存インストール
```
pip install -r requirements.txt
```
3) 外部要件
- FFmpeg をインストールし PATH を通す（例: `winget install Gyan.FFmpeg`）
  - 公式/配布: https://ffmpeg.org/  
    Windows バイナリ例: https://github.com/BtbN/FFmpeg-Builds/releases or https://www.gyan.dev/ffmpeg/builds/
- VOICEVOX ENGINE を起動（`GET /version` が 200 になること）
  - 公式サイト: https://voicevox.hiroshiba.jp/  
    ENGINE リリース: https://github.com/VOICEVOX/voicevox_engine/releases

4) 翻訳APIキーの設定（必要に応じて。CLIは自動読込）
- `.env` に以下を必要に応じて設定
  - `GROQ_API_KEY=...`（Groq 翻訳。既定モデル: `openai/gpt-oss-120b`。任意で `GROQ_MODEL` と `GROQ_BASE_URL` を上書き可）
  - `DEEPL_API_KEY=...`（DeepL 翻訳）
  - `GOOGLE_API_KEY=...`（Google Cloud Translation API v2）
  - `GEMINI_API_KEY=...`（Gemini 翻訳）

## venv 入門（はじめての方向け）
- venv はプロジェクト専用の Python 環境です。プロジェクトごとに依存関係を分離できます。
- 事前に Python がインストールされていることを確認します。
  - バージョン確認: `python --version`（または `py -V`）

手順（OS別）
- Windows PowerShell:
  1) `py -3.12 -m venv .venv`
  2) `./.venv/Scripts/Activate.ps1`
  3) `python -m pip install -U pip`
  4) `pip install -r requirements.txt`
  5) 終了時は `deactivate`
  - 実行ポリシーでエラーが出る場合は、管理者権限で `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` を実行後、PowerShell を再起動してください。

- Windows コマンドプロンプト:
  1) `py -3.12 -m venv .venv`
  2) `.\.venv\Scripts\activate`
  3) `python -m pip install -U pip`
  4) `pip install -r requirements.txt`
  5) `deactivate`

- macOS / Linux:
  1) `python3 -m venv .venv`
  2) `source .venv/bin/activate`
  3) `python -m pip install -U pip`
  4) `pip install -r requirements.txt`
  5) `deactivate`

venv が有効化されている目印: プロンプトの先頭に `(.venv)` が表示されます。

## 使い方（GUI）
プロジェクト直下で（パッケージモードで実行してください）
```
python -m app.main --gui
```
- Main タブ: URL（任意）、入出力先、翻訳モード、入出力言語、字幕出力、APIキー（任意）を設定
- Audio タブ: VOICEVOX の話者ID・速度・ピッチ・尺合わせの設定（速度の既定は 1.5）
  - 接続設定（host/port）と「接続テスト」で ENGINE の稼働確認
  - 「話者一覧を取得」で /speakers から話者/スタイル取得、検索ボックスでフィルタ可能
- STT タブ: Whisper（faster‑whisper）のモデル等を設定
- Transcripts タブ: 原文/翻訳テキストを表示（処理完了時に自動更新・再読込可）
- Subtitles タブ: SRT/VTT を表示（字幕ONのとき生成）
- Segments タブ: `segments_translated.json` の内容を表形式で表示
- Run タブ: 進捗バーとログを確認
  - 「ダウンロードをスキップ」「強制再実行」を必要に応じて使用
  - 「プレビュー圧縮MP4を作成」で軽量版 `*_preview.mp4` を同時出力（既定ON）
  - 「出力をクリア（MP4/MP3）」で既存出力を削除（オプション: テキスト/字幕も削除、全言語対象）

## 使い方（CLI）
基本形（YouTube URL を新規ダウンロードして処理）
```
python -m app.main --url "<YouTube URL>" --translate-mode argos --target-lang ja
```
既存の `work/input.mp4` を使ってダウンロードをスキップ（ダミー URL 可）
```
python -m app.main --url "placeholder" --skip-download --force
```
Groq で翻訳（キー必須。`.env` に `GROQ_API_KEY` を設定）
```
python -m app.main --url "placeholder" --translate-mode groq --skip-download --force
```
主なオプション
- `--translate-mode`: `argos | google | deepl | groq | gemini | mymemory`
- `--target-lang`: 出力言語（例: `ja`, `en`, `es`）
- `--speaker-id`: VOICEVOX 話者 ID（例: `1`）
- `--work-dir` / `--out-dir`: 作業/出力ディレクトリ
- `--skip-download`: 既存 `work/input.mp4` を使用
- `--force`: 中間キャッシュを無視して再処理
 - プレビュー圧縮（軽量MP4の追加出力）:
   - `--preview` を付けると `dubbed_<lang>_preview.mp4` を生成
   - 調整例: `--preview-height 720 --preview-crf 28 --preview-preset veryfast --preview-audio-bitrate 96k`

## 外部ツールの準備
- FFmpeg:
  - Windows (winget): `winget install Gyan.FFmpeg` など
  - Chocolatey: `choco install ffmpeg`
  - macOS: `brew install ffmpeg`
  - インストール後は新しいターミナルで `ffmpeg -version` が通ることを確認
- VOICEVOX ENGINE:
  - 公式配布からダウンロード・インストールし、アプリを起動
  - 動作確認: ブラウザで `http://127.0.0.1:50021/version` にアクセスして応答 200 を確認

## 設定ファイルと環境変数
- `config.yaml`: 既定の I/O、STT、翻訳、VOICEVOX、ダウンロード設定（既定の翻訳モードは `groq`）
  - `.env`（任意）: CLI 実行時に自動読込されます
  - `GROQ_API_KEY`（`translate-mode=groq`用。任意で `GROQ_MODEL`/`GROQ_BASE_URL`）
  - `GOOGLE_API_KEY`（`translate-mode=google`用）
  - `DEEPL_API_KEY`（`translate-mode=deepl`用）
  - `GEMINI_API_KEY`（`translate-mode=gemini`用）

主な設定（config.yaml）
- `translate.mode`: `groq`（既定, キー必要）/ `deepl` / `google` / `argos` / `gemini` / `mymemory`
- `translate.source_lang`: `auto` または `en`/`ja` など（STTが検出した言語を自動反映）
- `translate.target_lang`: 出力言語（例: `ja`）
- `stt` セクション（既定）: `model_size=medium`, `compute_type=int8`, `vad=true`, `chunk_minutes=10`
- `subs.enabled`: `true` で SRT/VTT を出力
- `output.preview.enabled`: `true` でプレビュー圧縮MP4を追加出力（`dubbed_<lang>_preview.mp4`）
- `output.preview.height|crf|preset|audio_bitrate`: 画質・サイズ調整
- `download.format`: yt‑dlp のフォーマット指定（mp4/m4a 優先例: `bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]`）
- `voicevox` セクション: `speaker_id`, `speed`（既定 1.5）, `pitch`（既定 0.0）, `host`, `port`
  - 追加の通信設定: `timeout_query`, `timeout_synth`, `retries`, `retry_backoff`

GUI も `python -m app.main --gui` で起動すれば `.env` を自動読込します。直接 `python app/gui.py` を実行した場合は読込まれません。Main タブで API キーを入力すると、その場で環境変数へ反映します（設定ファイルには保存しません）。

## 進捗表示
- GUI: Run タブにプログレスバーと現在ステップ（download/demux/stt/...）を表示
- CLI: `[PROGRESS] xx.x% step: message` を標準出力に表示

## 出力物
- `output/dubbed_<lang>.mp4`（映像＋吹き替え音声）
- `output/dubbed_<lang>.mp3`（吹き替え音声のみ）
- `output/transcript_original.md`（原文）
- `output/transcript_<lang>.md`（翻訳）
- `output/subs_<lang>.srt` / `output/subs_<lang>.vtt`（字幕ON時）
 - `output/dubbed_<lang>_preview.mp4`（プレビュー圧縮が有効な場合）

## 仕組みの概要
- ダウンロード: `yt-dlp`
- 映像/音声分離: `ffmpeg`（`video_only.mp4` と `audio.wav` に分離）
- 文字起こし: `faster-whisper`（Whisper の CTranslate2 実装、ローカル推論）
- 翻訳モード（概要）:
  - `groq`（APIキー必要, 既定）: OpenAI 互換 API。既定モデルは `openai/gpt-oss-120b`（`.env` で変更可）
  - `deepl`（APIキー必要）: 品質・一貫性が高く実務向き
  - `google`（APIキー必要）: 高速・安定
  - `argos`（オフライン）: モデル導入後はネット不要。精度は言語ペアに依存
  - `gemini`（APIキー必要）: 生成系。プロンプトで出力制御可能
  - `mymemory`（キー不要）: 予備の無料API。レート制限あり
- TTS: VOICEVOX ENGINE（速度/ピッチ/話者変更に対応）
- 合成: loudnorm → mux（MP4/AAC・MP3）
- 出力: `output/` に mp4/mp3/原文md/翻訳md（字幕ONで srt/vtt）
 - 追加（任意）: プレビュー圧縮 `dubbed_<lang>_preview.mp4`（GUIのチェック or `--preview`）

## トラブルシュート
- `ModuleNotFoundError: No module named 'app'`
  - `python app/main.py` ではなく `python -m app.main` で実行してください
- `ffmpeg が見つからない`
  - FFmpeg をインストールし、新しいシェルで PATH を有効化
- `VOICEVOX に接続できない`
  - ENGINE を起動（`http://127.0.0.1:50021/version` が応答）
‐ 翻訳がうまく進まない
  - `.env` に `GROQ_API_KEY` を設定しているか確認。ネットワーク制限やレート制限で失敗した場合は `argos` か `mymemory` に切替
- Opus 警告（WebM/Opus → MP4 時）
  - 実行に致命的でない場合が多いです。安定化には `download.format` を `bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]` へ変更を推奨

## よくある質問（FAQ）
- Q. 既存の動画ファイルから処理できますか？
  - A. `work/input.mp4` を用意し、`--skip-download` を指定してください。`--url` はダミー文字列で構いません。
- Q. 吹き替えが元の言語のままになります
  - A. 翻訳が原文パススルーになっている可能性があります。`--force` で再実行し、`work/segments_translated.json` の `text_translated` が翻訳されているか確認してください。必要に応じて `deepl` や `google` に切替えてください。
- Q. VOICEVOX の話者IDはどこで確認できますか？
  - A. GUIの Audio タブ「話者一覧を取得」を押すと `/speakers` の一覧から選択でき、選択で `speaker_id` に反映します。

## 参考
- 詳細な開発向けドキュメントは `codex.md` と `docs/` を参照してください

---
## スクリーンショット
以下の画像を `docs/images/` に配置すると README から参照されます。

![GUI Main タブ](docs/images/gui_main.png)
![GUI Run タブ](docs/images/gui_run.png)

画像がない場合は上記はプレースホルダーとして表示されません。実行中の画面を保存して配置してください。
