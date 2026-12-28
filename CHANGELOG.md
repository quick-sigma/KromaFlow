# Changelog

All notable changes to KromaFlow are documented here.

## [0.5.2] — 2026-12-28

Controllable processing queue.

### Added

- **Cancel pending jobs:** `DELETE /api/queue/jobs/{job_id}` marks an enqueued job as `cancelled`, releases its `image_data`, and broadcasts `job_cancelled`; returns 404 for unknown jobs and 409 for jobs already processing/completed/failed/cancelled. The processing loop skips cancelled queue entries and pending counts exclude them.
- **Clear finished jobs:** `POST /api/queue/clear` removes completed/failed/cancelled jobs from the queue history and broadcasts `queue_cleared`.
- **Memory release:** `ProcessingJob.image_data` is dropped as soon as the pipeline opens the image, on failure and after each job finishes.
- **UI controls:** Cancel button on enqueued rows (`MiniatureList`), Clear finished button in the processing dock (`App`), and new queue-store actions `cancelEntry` / `clearFinished` handling `job_cancelled` / `queue_cleared`.
- Tests: 4 backend tests (`Backend/tests/test_queue_manager.py`) and 4 frontend store tests (`processing-queue.test.ts`). Totals: 378 backend + 198 frontend.
- Frontend package version bumped to `0.5.2`.

### Changed

- README/README-es document the new queue endpoints, UI controls and test totals.

## [0.5.1] — 2026-12-27

Pipeline recipes in the UI.

### Added

- **Recipes dialog in the pipeline editor:** the «Recipes» button lists the 8 built-in recipes (Web AVIF, Responsive srcset, Favicon package, Watermark removal + AVIF, AI upscale + AVIF, Background removal + PNG, Edit + WebP, Square avatar WebP) with translated title/description, step badges, validity and a one-click load; it asks for confirmation before replacing a non-empty pipeline.
- **REST endpoint `GET /api/pipeline-examples`:** exposes the same validated recipes as the MCP tool `list_pipeline_examples` through a shared `pipeline_examples_payload()` helper, including normalized configs.
- Tests: 2 backend tests for the endpoint, 5 `PipelineExamplesDialog` tests and 1 editor integration test. Totals: 374 backend + 194 frontend.
- Frontend package version bumped to `0.5.1`.

### Changed

- `docs/MCP.md` notes that the recipe catalog is shared between MCP and the UI.
- README/README-es updated for the Recipes button and test totals.

## [0.5.0] — 2026-12-26

Real image editing, editable output lists and tooling cleanup.

### Added

- **Rotate & Flip step** (`rotate_flip`): clockwise 90°/180°/270° rotation plus horizontal/vertical mirror; lossless transposes, repeatable, pure Pillow.
- **Crop step** (`crop`): aspect-ratio crop (`free`, `1:1`, `4:3`, `3:2`, `16:9`, `9:16`) with 9 anchors and a scale slider (10–100 %); repeatable.
- **Color Adjust step** (`color_adjust`): brightness, contrast, saturation and sharpness sliders (−100…+100) plus a grayscale switch; alpha is preserved; repeatable.
- **WebP Image Output step** (`webp_fmt`): lossy WebP with quality 0–100, supports alpha transparency; now a real output formatter (15 steps total: 8 processors, 5 output formatters, 2 distributions).
- **Editable size lists in the UI**: `StepConfigDialog` renders `frontend_type: "number_list"` fields as toggle chips for suggested values plus a custom-size input. SRCSet widths and favicon sizes are editable again with validation (sorted/deduplicated, 16–8192 px widths, 8–1024 px icons, at least one selected).
- **EXIF auto-orientation on ingestion**: uploaded photos with an EXIF orientation tag are decoded upright (`ImageOps.exif_transpose`) in the synchronous endpoint, the shared queue and MCP runs.
- **Tests**: `Backend/tests/test_edit_steps.py` (41 tests) for the new steps, WebP output, EXIF orientation, number-list schemas, denoise removal and ICO extension mapping; 3 HTTP integration tests in `test_main.py` (editor pipeline to WebP, EXIF auto-orientation, SVG rejection); `StepConfigDialog.test.tsx` (3 tests) for the list editor. Totals: 372 backend + 188 frontend.
- **CI workflow** (`.github/workflows/ci.yml`): backend pytest (without torch/transformers/torchvision) and frontend lint + Vitest + Vite build on push, pull request and manual dispatch.

### Changed

- `Backend/steps_config.py` registers the new editor steps; `steps_config` / `main.py` / `queue_manager.py` share `image_io.open_image_auto_oriented`.
- MCP pipeline examples add `webp_edit_export` and `square_avatar_webp`; the `ai_upscale_avif` example no longer sends `denoise_enabled`.
- Spanish `stepConfig.fields` labels completed for all steps (adjust, avif_fmt, srcset_dist, favicon_dist, rotate_flip, crop, color_adjust, webp_fmt); loading screen strings localized (`chrome.loadingTitle` / `chrome.loadingSubtitle`).
- `frontend` package version bumped to `0.5.0`.
- README/README-es corrected: Adjust is described as alpha auto-crop (not brightness/contrast), Color Adjust is documented separately, WebP output is listed truthfully, the multi-threaded AVIF claim was removed, SVG was removed from supported formats, and project structure/status/CI notes were updated.
- `docs/MCP.md` updated for 15 steps and corrected input/output formats.

### Fixed

- **SVG false support removed**: SVG is no longer offered in the upload accept list, translations, MCP suffixes or docs — Pillow cannot decode SVG and uploads failed with HTTP 400.
- **Real-ESRGAN no-op `denoise_enabled` switch removed** from the schema and UI (old saved configs still validate because Pydantic ignores the extra key).
- **ICO results keep the `.ico` extension**: `image/x-icon` now maps to `.ico` in the content-type extension table (previously downloaded as `.bin`).

## [0.4.0] — 2026-12-24

Pyramidbuilder visual identity + processing particle field.

### Added

- **Pyramidbuilder design system:** abyss-blue/deep-indigo surfaces, ice/mist ink, cyan and pink-glitch accents, amber warnings, 2–3px archival corners, grain overlay, corner ticks (`+`), editorial micro-labels and engraved grid workspace.
- **Self-hosted typography:** Cormorant Garamond (display), Instrument Sans (body) and JetBrains Mono (UI/labels) via `@fontsource-variable` (no Google Fonts dependency).
- **New geometric brand mark** (`BrandMark`) — pyramid, axis and cyan/pink flow seal — plus matching `favicon.svg`; removed the old purple raster logos from the navbar.
- **`ParticleField` canvas:** subtle constellation/stardust ambient in idle; while jobs are enqueued/processing it raises energy and draws cyan/pink data streams with trails. Respects `prefers-reduced-motion` and pauses when the tab is hidden; disabled in jsdom tests.
- **Processing dock:** gradient cyan→pink progress bar with animated glow, moving spark particles, scan-line overlay, rotating sigil and localized "Shaping the matter…" label. The dock, scan-lines and active particle mode now only appear while jobs are active.
- Localized decorative chrome strings in English and Spanish (`chrome.*`, eyebrows, drop hint, working label).
- Tests for `ParticleField` (2 new tests; frontend total 185).

### Changed

- Restyled navbar/topline, dropzone, pipeline editor & flow nodes, image rows, dialogs, step search, settings, save dialog and image explorer around the new tokens and typography.
- Fixed fixed-dialog positioning: removed `backdrop-filter`/stacking-context from the sidebar so `StepSearch`, `StepConfigDialog` and `SavePipelineDialog` cover the full viewport instead of being trapped in the 320px column.
- Frontend package version bumped to `0.4.0`; README/README-es badges, screenshots and status updated.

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
