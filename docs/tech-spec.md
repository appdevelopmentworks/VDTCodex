# 技術仕様書（YouTube 吹き替え・翻訳 デスクトップアプリ）
**版**: v1.0  
**作成日**: 2025-08-27  
**作成者**: 開発チーム

---

## 1. 全体アーキテクチャ
- **GUI**: PySide6（Qt Widgets）
- **DL**: yt-dlp
- **分離/合成**: FFmpeg
- **STT**: faster-whisper（CPU, compute_type=int8 既定）
- **翻訳**: Argos Translate（既定）/ Google / DeepL（切替式）
- **TTS**: VOICEVOX ENGINE（HTTP: :50021）
- **言語/設定**: `config.yaml` + `.env`
- **配布**: PyInstaller（onefile/onedir 選択）

### ディレクトリ構成
```
app/
  main.py
  ui/                # .ui or .py（Qt Designer 連携）
  core/
    download.py      # yt-dlp ラッパ
    demux.py         # ffmpeg 分離
    stt.py           # faster-whisper
    translate.py     # argos/google/deepl 抽象化
    tts_voicevox.py  # VOICEVOX HTTP クライアント
    mux.py           # 合成/整音
    subtitles.py     # SRT/VTT 生成
    pipeline.py      # ジョブ管理（再実行/キャッシュ）
  bin/               # ffmpeg/yt-dlp を同梱
  models/            # whisper, argos など（初回DL可）
  work/              # 中間生成物
  output/            # 最終成果物
  config.yaml
```

## 2. データフロー（シーケンス）
1) `download(url) → input.mp4`  
2) `demux(input.mp4) → video_only.mp4, audio.wav(16k)`  
3) `stt(audio.wav) → segments.json`（`[{start,end,text}]`）  
4) `translate(segments, src→tgt) → segments_translated.json`（`text_translated`を付与）  
5) `tts_voicevox(segments_translated) → dubbed.wav`（速度調整）  
6) `loudnorm(dubbed.wav) → dubbed_ln.wav`  
7) `mux(video_only.mp4 + dubbed_ln.wav) → dubbed_<lang>.mp4` ＋ `dubbed_<lang>.mp3`  
8) `md/srt/vtt` を整形出力。

## 3. 主要フォーマット
**segments.json**
```json
[
  {"start": 1.23, "end": 4.56, "text": "Hello world"},
  {"start": 4.56, "end": 7.89, "text": "..."} 
]
```
**segments_translated.json**
```json
[
  {"start":1.23,"end":4.56,"text":"Hello world","text_translated":"こんにちは世界"} 
]
```

## 4. VOICEVOX ENGINE API（使用範囲）
- `GET /speakers` … 話者/スタイル一覧を取得。
- `POST /audio_query?text=...&speaker=ID`
- `POST /synthesis?speaker=ID`（Body: audio_query JSON）
- （任意）`GET /version` で稼働確認。

### 尺合わせアルゴリズム（擬似）
```
for seg in segments_translated:
  target_len = seg.end - seg.start
  tmp_audio = tts(text_translated, speed=1.0)
  scale = clamp(0.75, 1.25, target_len / len(tmp_audio))
  audio = tts(text_translated, speed=scale)
  audio = pad_or_trim(audio, target_len, max_slack=0.15s)
  append(audio)
```
- `speedScale` の再合成で追従。±150ms を許容し残差は無音パディング。

## 5. STT（faster-whisper）設定
- 既定: `model_size="small"`, `device="cpu"`, `compute_type="int8"`, `vad_filter=True`。
- 長尺最適化: 8–12 分チャンク、並列=2（CPU コアと相談）。

## 6. 翻訳抽象化
```python
def translate_segments(segments, src, tgt, mode="argos"):
  if mode == "argos":  # オフライン
     ...  # argostranslate.translate.translate
  elif mode == "google":
     ...  # google-cloud-translate v2
  elif mode == "deepl":
     ...  # deepl.Translator
```
- Argos モデルは初回自動ダウンロード or 同梱。

## 7. 例外処理・再実行
- ステップごとに成果物をキャッシュ（`work/step.ok`）。
- 失敗時は当該ステップから再開、GUI で「リトライ」ボタン。

## 8. ログ設計
- `logs/app.log` にローテーション（10MB×5）。
- ステップ開始/終了、コマンドライン（ffmpeg/yt-dlp）、所要時間を INFO。
- 例外スタックは ERROR。ユーザー向けは要約メッセージ。

## 9. 設定
**config.yaml（例）**
```yaml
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

**.env（例）**
```
GOOGLE_API_KEY=
DEEPL_API_KEY=
```

## 10. 依存関係（pip）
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

## 11. ビルド/配布（Windows）
- `pyinstaller app/main.py -n yt_dubber --onefile --add-data bin/ffmpeg.exe;bin --add-data bin/yt-dlp.exe;bin`
- `bin/` に ffmpeg/yt-dlp を配置。VOICEVOX ENGINE は別インストール or 同梱起動バッチを提供。

## 12. GUI 画面（概要）
- **Main**: URL、保存先、言語、翻訳モード、API キー。
- **Audio**: VOICEVOX 話者一覧、速度/ピッチ、尺合わせ。
- **STT**: モデル、INT8、チャンク長、VAD。
- **Run**: 進捗バー、ログ、出力をエクスプローラで開く。

## 13. テスト計画
- **単体**: download, demux, stt, translate, tts, mux それぞれの I/O を固定入力で検証。
- **結合**: 3分/10分のサンプルで end-to-end（同期ズレ ≤ 300ms）。
- **回帰**: 例外系（VOICEVOX 未起動、API キー未設定、容量不足）。

## 14. 品質・性能
- CPU 前提のため、STT small/int8。翻訳/TTS を並列（最大2–3）。
- FFmpeg は copy パスを優先し再エンコードを極力回避。

## 15. ライセンス/告知
- VOICEVOX 各キャラクターの利用条件に従うこと（商用・クレジット等）。
- YouTube 規約と著作権順守のダイアログ/チェック必須。

## 16. コマンド例
```
yt-dlp -f "bestvideo*+bestaudio/best" -o work/%(id)s.%(ext)s <URL>
ffmpeg -y -i input.mp4 -an -c:v copy work/video_only.mp4
ffmpeg -y -i input.mp4 -vn -ac 1 -ar 16000 -c:a pcm_s16le work/audio.wav
ffmpeg -y -i out_dubbed.wav -af loudnorm work/dubbed_ln.wav
ffmpeg -y -i work/video_only.mp4 -i work/dubbed_ln.wav -c:v copy -c:a aac -shortest output/dubbed_ja.mp4
ffmpeg -y -i work/dubbed_ln.wav -vn -c:a libmp3lame output/dubbed_ja.mp3
```

---
© Project Team
