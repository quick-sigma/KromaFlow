# Changelog

All notable changes to KromaFlow are documented here.

## [0.3.0] — 2026-12-24

MCP layer, OpenCode integration and start/stop skill.

### Added

- **MCP layer in the backend** (`Backend/mcp_layer.py`, FastMCP 1.30, 22 tools + 6 resources)
  served over **Streamable HTTP at `http://127.0.0.1:55558/mcp`** from the same FastAPI
  process, sharing queue, settings, models, metadata and storage with the UI.
- Tools for catalog/discovery (`overview`, `list_steps`, `get_step`,
  `list_pipeline_examples`, `validate_pipeline`), pipeline library (`save_pipeline`,
  `list_pipelines`, `get_pipeline`, `delete_pipeline`), execution (`process_image`,
  `process_batch`, `enqueue_images`, `get_queue_status`, `wait_for_jobs`),
  results/distributions (`list_results`, `get_result`, `export_result`, `delete_result`)
  and settings/models (`get_settings`, `set_hf_token`, `clear_hf_token`,
  `unload_idle_models`).
- Resources: `kromaflow://guide`, `kromaflow://steps`, `kromaflow://pipelines`,
  `kromaflow://results`, `kromaflow://queue`, `kromaflow://settings`.
- **`scripts/install_opencode.py`** (idempotent, backs up config) installs the
  `iniciar-kromaflow` skill and registers the remote MCP server `kromaflow` in OpenCode.
- **`skills/iniciar-kromaflow/SKILL.md`** + **`scripts/start_system.py`** (stdlib-only,
  `--status`, `--dry-run`, `--stop`, `--restart`, `--no-frontend`, PID/log checks)
  to start backend+MCP and frontend verifiably.
- **`Backend/tests/test_mcp.py`**: 13 tests covering tools, pipeline library, sync
  processing, distributions, export/delete, settings, `KROMAFLOW_MCP_ROOTS` and a real
  Streamable HTTP integration test with uvicorn + MCP client + shared queue.
- `docs/MCP.md` reference.

### Changed

- `Backend/main.py`: mounts the MCP app at `/mcp` (root mount after existing routes),
  enters `mcp.session_manager.run()` in lifespan, and supports
  `KROMAFLOW_STORAGE_DIR` (used for isolated tests/deployments).
- `Backend/requirements.txt`: added `mcp==1.30.0`.
- Frontend package version bumped to `0.3.0`.

## [0.2.0] — 2026-12-24

Maintenance update: KromaFlow returns to active maintenance with refreshed
dependencies, a green test suite and real screenshots.

### Changed

- **Frontend dependencies** upgraded to React 19.3.1, Vite 8.4.5, TypeScript 7.1.2,
  Tailwind CSS 4.3.5, Framer Motion 15.0.3, i18next 27.2.16, react-i18next 18.0.4,
  Zustand 5.1.1, Vitest 5.1.2, oxlint 1.99.0 and Testing Library 16.3.3 / jest-dom 8.0.0.
- **Backend dependencies** upgraded to FastAPI 0.168.4, Uvicorn 0.58.0, Pillow 13.0.0,
  OpenCV 5.1.0.95, ONNX Runtime 1.32.0, NumPy 2.5.5, `remove-ai-watermarks` 0.94.5,
  PyTorch 2.16.0, torchvision 0.29.2 and Transformers 4.57.6 (kept on 4.x for
  `AutoModelForImageSegmentation`; `huggingface-hub` pinned to 0.36.2).
- Backend requirements rewritten as direct, pinned dependencies with comments and a new
  `requirements-dev.txt` for the test runner.
- Frontend package version bumped to `0.2.0` with `engines.node >= 22`.
- `jsdom` pinned to `^30.1.3` while Vitest 5.1.2 ships its jsdom 31 Blob compatibility fix.

### Fixed

- Vitest setup now imports `@testing-library/jest-dom/vitest`, restoring the custom
  matchers and TypeScript types with jest-dom 8.
- AVIF formatting, srcset distribution and watermark-removal tests pass again thanks to
  Pillow 13 and the updated `remove-ai-watermarks` package (315/315 backend tests).
- Saved pipelines are now initialised lazily in `PipelineEditor` (removes the only
  oxlint warning); Vite config uses `import.meta.dirname` (removes the config warning).
- Removed tracked `__pycache__` bytecode from version control.

### Added

- Missing MIT `LICENSE` file (README already declared MIT).
- Real screenshots from the running app (`docs/screenshots/en` and `docs/screenshots/es`)
  plus maintenance status sections in `README.md` and `README-es.md`.
- `CHANGELOG.md`.

### Verification

- Backend: `pytest` → **315 passed** (Python 3.14.10).
- Frontend: `npm test` → **183 passed** (12 files), `npm run build` and `npm run lint` clean.
- `npm audit --omit=dev` → 0 vulnerabilities.
- `uv pip install --dry-run -r Backend/requirements.txt` resolves on Python 3.14 / Linux x86_64.
