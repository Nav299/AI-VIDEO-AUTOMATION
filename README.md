# NEXUS AI Studio

Private, independent AI-powered autonomous animated children's story creation and compliant multi-platform publishing studio.

## Directory Layout

- `frontend/` — Next.js App Router dashboard (`npm run dev` / `npm run build`)
- `backend/` — FastAPI server, SQLAlchemy persistence, state machine, configuration
- `agents/` — Autonomous topic selector, multilingual story brain (`en`, `te`, `hi`), child-safety validator
- `engines/` — Modular interfaces & implementations (hardware profiler, 2D illustration, FFmpeg motion fallback, TTS/music/SFX, captions, FFmpeg renderer, thumbnails)
- `workflows/` — End-to-end production pipeline runner
- `models/` — Evaluated open-source model & license compatibility catalog (`catalog.json`)
- `assets/` — Static studio assets
- `storage/` — Local SQLite database and generated job artifacts (gitignored)
- `publishing/` — Official YouTube Data API v3 & Meta Reels interfaces, approval gates, daily quotas, duplicate guard
- `analytics/` — Production metrics, cost ledger, and license compliance summary
- `scheduler/` — Autonomous queue scheduler with backpressure and kill switches
- `tests/` — Automated unit and end-to-end integration tests
- `documentation/` — Hardware audit and architecture specification

## Quick Start

```bash
# 1. Start FastAPI backend (using isolated .venv)
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# 2. Start Next.js dashboard (in frontend/)
npm run build && npm run start -- -p 3000

# 3. Run verification tests
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
