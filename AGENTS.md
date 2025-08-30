# Repository Guidelines

## Project Structure & Module Organization
- `app/`: Application code
  - `core/`: Pipeline steps (download, demux, STT, translate, TTS, mux, subs, preflight)
  - `ui/`: PySide6 GUI (tabs for Main/Audio/STT/Run/Transcripts/Subtitles/Segments)
  - `main.py`: CLI/GUI entrypoint
- `config.yaml`: Runtime configuration (I/O, translate, voicevox, output.preview)
- `requirements.txt`: Python dependencies
- `work/`, `output/`, `logs/`: Generated intermediates, artifacts, logs
- `docs/`: Specs and images; `README.md`: usage and setup

## Build, Test, and Development Commands
- Create venv & install deps
  - Windows: `py -3.12 -m venv .venv && .\\.venv\\Scripts\\Activate.ps1 && pip install -r requirements.txt`
  - macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`
- Run GUI: `python -m app.main --gui`
- Run CLI (existing input, Groq):
  - `python -m app.main --url "placeholder" --skip-download --translate-mode groq --force`
- Optional preview output: add `--preview`

## Coding Style & Naming Conventions
- Python 3.10+ with type hints; keep functions small and composable.
- Follow existing module layout; prefer `snake_case` for files, functions, and variables; `PascalCase` for classes.
- Logging: use `logging.getLogger(__name__)`; do not print in library code.
- Keep changes minimal, focused, and consistent with surrounding style.

## Testing Guidelines
- Framework: pytest (add if missing). Place tests under `tests/` mirroring `app/core/` (e.g., `tests/test_translate.py`).
- Name tests `test_*.py`; use small, deterministic fixtures (sample WAV/JSON).
- Run tests: `pytest -q` (from repo root).

## Commit & Pull Request Guidelines
- Commits: imperative mood, concise scope (e.g., "Add VOICEVOX retry/backoff").
- PRs must include: rationale, summary of changes, manual test steps, screenshots for GUI updates, and links to issues.
- Update `README.md`/`config.yaml` when flags or user flows change.
- Do not commit secrets (`.env`) or large binaries; prefer sample stubs.

## Security & Configuration Tips
- External tools required: FFmpeg in PATH; VOICEVOX ENGINE running at `http://127.0.0.1:50021`.
- API keys via `.env` (CLI auto-loads). Never hardcode keys; avoid committing `.env`.
- Networked translators (DeepL/Google/Gemini) incur cost; keep defaults on keyless options for development.
