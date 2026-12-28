# 🔮 KromaFlow — Advanced Image Pipeline Engine

<p align="center">
  <img src="Logo/github-banner.png" alt="KromaFlow Banner" width="100%" style="border-radius: 8px;" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Theme-Abyss%20%7C%20Cyan%20%7C%20Pink-040b1d?style=for-the-badge&labelColor=7ee3ff" alt="Theme" />
  <img src="https://img.shields.io/badge/Focus-Batch--Processing-f25f5c?style=for-the-badge" alt="Batch" />
  <img src="https://img.shields.io/badge/Editor-Node--Based-7261a3?style=for-the-badge" alt="Nodes" />
  <img src="https://img.shields.io/badge/Stack-Python%20%7C%20React-7ee3ff?style=for-the-badge&labelColor=040b1d" alt="Stack" />
  <img src="https://img.shields.io/badge/AI-Real--ESRGAN%20%7C%20BRIA-ff6ba6?style=for-the-badge&labelColor=040b1d" alt="AI" />
</p>

<p align="center">
  <a href="README-es.md"><strong>🇪🇸 Versión en español</strong></a>
</p>

---

## 🛠️ Project status — maintenance update (December 2026)

KromaFlow is back under active maintenance. The December 2026 update refreshes the stack and leaves the test suite green:

- **Frontend:** React 19.3, Vite 8.4, TypeScript 7.1, Tailwind CSS 4.3, Framer Motion 15, i18next 27, Zustand 5.1, Vitest 5.1. `jsdom` is pinned to 30.1.x while Vitest 5.1 resolves its jsdom 31 Blob compatibility issue.
- **Backend:** FastAPI 0.168, Uvicorn 0.58, Pillow 13 (native AVIF), OpenCV 5.1, ONNX Runtime 1.32, `remove-ai-watermarks` 0.94.5, PyTorch 2.16, Transformers 4.57 (kept on 4.x for `AutoModelForImageSegmentation`), NumPy 2.5.
- **Quality:** **378 backend tests (including 13 MCP tests) + 198 frontend tests** passing; frontend lint and production build clean; **CI workflow** runs pytest + lint + Vitest + Vite build on every push/PR.
- **Docs & licensing:** added the missing MIT `LICENSE`, fresh screenshots, `requirements-dev.txt`, `docs/MCP.md` and `CHANGELOG.md`.
- **MCP layer + OpenCode (v0.3.0):** Streamable HTTP MCP server at `http://127.0.0.1:55558/mcp` with 22 tools + 6 resources, `scripts/start_system.py`, `scripts/install_opencode.py` and the `iniciar-kromaflow` skill.
- **Pyramidbuilder visual identity (v0.4.0):** abyss-blue/ice/cyan/pink palette, self-hosted Cormorant Garamond + Instrument Sans + JetBrains Mono, new geometric brand mark & favicon, archival frame/corner ticks/grain, and an interactive particle field that turns into cyan/pink data streams while the queue is processing.
- **Image editor + editable output (v0.5.0):** **Rotate & Flip**, **Crop** (aspect ratio, anchor, scale), **Color Adjust** (brightness, contrast, saturation, sharpness, grayscale) and **WebP output**; EXIF auto-orientation on upload; SRCSet widths and favicon sizes editable in the UI with toggle chips and custom values (15 steps total).
- **Pipeline recipes (v0.5.1):** the editor's **Recipes** button lists the 8 validated recipes from `GET /api/pipeline-examples` (shared with MCP), with step badges, translated titles and confirmation before replacing the current pipeline.
- **Controllable queue (v0.5.2):** cancel enqueued jobs (`DELETE /api/queue/jobs/{job_id}`), clear completed/failed/cancelled history (`POST /api/queue/clear`), release each job's image bytes as soon as the image is opened or the job fails/is cancelled, WebSocket events `job_cancelled` / `queue_cleared`, a **Cancel** button on queued rows and **Clear finished** in the progress dock.

Next maintenance steps: queue/library controls (retry, shared pipeline library), AI environment (torch/transformers + GPU ONNX), browser E2E tests and a migration plan for Transformers 5.

## 📸 Screenshots

| Workspace: pipeline + batch results | Processing: particle streams + progress dock |
|---|---|
| ![KromaFlow workspace](docs/screenshots/en/workspace.webp) | ![KromaFlow processing with particle streams](docs/screenshots/en/processing.webp) |

| Step configuration | Step library |
|---|---|
| ![Resize step configuration](docs/screenshots/en/resize-config.webp) | ![Pipeline step library](docs/screenshots/en/step-library.webp) |

![Processed image explorer](docs/screenshots/es/image-explorer.webp)

---

## 🎬 Demos

<p align="center">
  <table>
    <tr>
      <td align="center"><strong>Wallpaper Upscaling</strong></td>
      <td align="center"><strong>Icon Processing</strong></td>
      <td align="center"><strong>Batch Processing</strong></td>
    </tr>
    <tr>
      <td><a href="https://streamable.com/i80wvx"><img src="video/WallpaperUpscalingDemo-thumb.png" alt="Wallpaper Upscaling Demo" width="100%"></a></td>
      <td><a href="https://streamable.com/b7y3z4"><img src="video/IconProcessingDemo-thumb.png" alt="Icon Processing Demo" width="100%"></a></td>
      <td><a href="https://streamable.com/2f4yoz"><img src="video/BatchProcessingDemo-thumb.png" alt="Batch Processing Demo" width="100%"></a></td>
    </tr>
  </table>
</p>

---

## 📖 Installation instructions

> 🧭 **Looking for a step-by-step setup guide?**  
> See [**INSTALLATION.md**](INSTALLATION.md) for detailed instructions on installing KromaFlow on **Windows**, **Linux**, and **macOS**, including system dependencies, GPU setup, and troubleshooting.
>
> 🇪🇸 ¿Prefieres español? Consulta la [**INSTALLATION-es.md**](INSTALLATION-es.md).

---

## 🔌 MCP layer (OpenCode) — v0.3.0

KromaFlow now exposes its pipeline engine, shared queue, results, settings and step catalog as an **MCP server inside the FastAPI backend** (same process; Streamable HTTP at `http://127.0.0.1:55558/mcp`, loopback only):

- **22 tools + 6 resources** (`kromaflow://guide`, `steps`, `pipelines`, `results`, `queue`, `settings`): create/validate/save pipelines, run single/batch/queue jobs, list/export/delete results and distributions, manage the HF token, unload idle models.
- **OpenCode registration & skill:** `python3 scripts/install_opencode.py` copies the `iniciar-kromaflow` skill and registers the remote MCP server `kromaflow` in `~/.config/opencode/opencode.json`.
- **Verified start/stop:** `python3 scripts/start_system.py` starts backend+MCP and Vite with health checks (`--status`, `--dry-run`, `--stop`, `--restart`, `--no-frontend`).
- Full reference (tools, resources, pipeline format, security, limits): [**docs/MCP.md**](docs/MCP.md).

---

## 🌌 Overview

**KromaFlow** is a cutting-edge image processing suite that lets you design, visualize, and execute complex image pipelines through an intuitive drag-and-drop editor. Upload your assets, chain operations in seconds, and process massive batches with pixel-perfect precision.

Whether you're a developer automating asset pipelines or a designer needing consistent batch output, KromaFlow gives you the power of production-grade image processing — no CLI gymnastics required.

---

## ⚡ Key Features

<p align="center">
  <table>
    <tr>
      <td align="center" width="33%">🎛️</td>
      <td align="center" width="33%">🧠</td>
      <td align="center" width="33%">🧼</td>
    </tr>
    <tr>
      <td align="center"><strong>Pipeline Editor</strong></td>
      <td align="center"><strong>AI Super-Resolution</strong></td>
      <td align="center"><strong>Smart Watermark Removal</strong></td>
    </tr>
    <tr>
      <td>Design your workflow visually — drag, drop, and reorder processing steps, or start from a built-in recipe. Fine-tune parameters in real time before you run.</td>
      <td>Upscale images to HD using <strong>Real-ESRGAN</strong> neural networks. Sharp focus, artifact-free, even on complex textures.</td>
      <td>Advanced alpha-channel detection and inverse blending to cleanly remove watermarks, logos, and overlaid text.</td>
    </tr>
    <tr>
      <td align="center" width="33%">📦</td>
      <td align="center" width="33%">🖼️</td>
      <td align="center" width="33%">📊</td>
    </tr>
    <tr>
      <td align="center"><strong>AVIF & Premium Export</strong></td>
      <td align="center"><strong>Background Removal</strong></td>
      <td align="center"><strong>Batch Queue Manager</strong></td>
    </tr>
    <tr>
      <td>Encode to <strong>AVIF</strong> (Pillow native), <strong>WebP</strong>, PNG, JPEG or ICO, plus responsive srcset and favicon packages. Slash file sizes without sacrificing quality.</td>
      <td>Remove backgrounds with <strong>BRIA RMBG-1.4</strong>, a state-of-the-art transformer model running locally via HuggingFace.</td>
      <td>Monitor mass processing with a live progress bar and real-time per-file reports. <em>To Process</em> / <em>Processed</em> at a glance.</td>
    </tr>
    <tr>
      <td align="center" width="33%">🔄</td>
      <td align="center" width="33%">📐</td>
      <td align="center" width="33%">🌐</td>
    </tr>
    <tr>
      <td align="center"><strong>Rotate, Crop & Color</strong></td>
      <td align="center"><strong>SRCSet & Favicons</strong></td>
      <td align="center"><strong>i18n Ready</strong></td>
    </tr>
    <tr>
      <td>Fit, fill, stretch — resize with presets or custom dimensions. Rotate/flip, crop by aspect ratio, adjust brightness, contrast, saturation, sharpness or grayscale, and auto-crop transparent bounds.</td>
      <td>Auto-generate responsive image sets (HTML <code>srcset</code>) and multi-resolution favicon packages. Pick the widths and icon sizes right in the editor.</td>
      <td>Full English and Spanish support built-in. Add more locales effortlessly via i18next.</td>
    </tr>
  </table>
</p>

---

## 🚀 Quick Start

### Prerequisites

- **Python 3.14+** and **Node.js 22+**
- A **HuggingFace token** (for AI models) — [get one free](https://huggingface.co/settings/tokens)

### 1. Clone & Install

```bash
git clone https://github.com/quick-sigma/KromaFlow.git
cd kromaflow

# Backend
cd Backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

### 2. Start Development Servers

```bash
# From the project root — starts both servers + opens browser
chmod +x run.sh && ./run.sh
```

Or individually:

```bash
# Backend (port 55558)
cd Backend && source .venv/bin/activate && python main.py

# Frontend (port 55559)
cd frontend && npm run dev
```

### 3. Open the App

Navigate to **http://localhost:55559** — you'll see the KromaFlow pipeline editor.

1. **Upload** one or more images.
2. **Build** your pipeline by adding, reordering, and configuring steps.
3. **Process** and watch the batch queue work through your files.
4. **Download** the results individually or as a ZIP.

---

## ⛔ Do Not Deploy — Dev Tool Only

> **KromaFlow is a local development tool, not a production-ready application.**

This project was built as a **personal/experimental utility** for batch image processing on your local machine. It is **not designed, tested, or hardened** for deployment to the public internet or production environments.

**What's missing for production:**
- ❌ No authentication or user management
- ❌ No rate limiting or request validation at scale
- ❌ No persistent database (in-memory settings, filesystem storage)
- ❌ No HTTPS, CSP, or security headers by default
- ❌ No containerization or orchestration config
- ❌ No audit logging or monitoring

Use it on `localhost` for your own workflows. If you need production-grade image processing, explore dedicated SaaS solutions or harden this codebase with proper auth, infra, and security before considering deployment.

---

## 🧪 Running Tests

```bash
./test.sh
```

Or manually:

```bash
# Backend tests (install dev dependencies once: pytest)
cd Backend && source .venv/bin/activate && pip install -r requirements-dev.txt && pytest

# Frontend tests
cd frontend && npm run test
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS v4, Zustand, Framer Motion |
| **Backend** | Python 3.14, FastAPI, Uvicorn, Pillow, OpenCV |
| **AI/ML** | Real-ESRGAN, BRIA RMBG-1.4, PyTorch, ONNX Runtime |
| **Output Formats** | PNG, JPEG, AVIF, WebP, ICO (plus SRCSet/Favicon ZIP packages) |
| **Distribution** | HTML SRCSet, Favicon packages, ZIP archives |
| **MCP** | Python MCP SDK 1.30 (FastMCP), Streamable HTTP `/mcp`, 22 tools + 6 resources |

---

## 📁 Project Structure

```
kromaflow/
├── .github/workflows/ci.yml  # CI: pytest + lint + vitest + build
├── Backend/             # FastAPI image processing engine
│   ├── main.py          # API server + WebSocket queue
│   ├── step.py          # Pipeline step abstraction
│   ├── steps_config.py  # All registered pipeline steps
│   ├── image_io.py      # Image decoding + EXIF auto-orientation
│   ├── resize_step.py   # Resize operations
│   ├── adjust_step.py   # Alpha auto-crop (trim transparent bounds)
│   ├── rotate_flip_step.py  # Rotate & mirror
│   ├── crop_step.py     # Aspect-ratio crop (anchor + scale)
│   ├── color_step.py    # Brightness/contrast/saturation/sharpness/grayscale
│   ├── bg_removal.py    # Background removal (BRIA model)
│   ├── real_esrgan_step.py  # AI super-resolution
│   ├── watermark_remover.py # Watermark removal
│   ├── srcset_distribution.py  # Responsive image sets
│   ├── favicon_distribution.py  # Favicon generation
│   └── tests/           # pytest suite
├── frontend/            # React + Vite UI
│   └── src/
│       ├── components/  # UI components
│       ├── stores/      # Zustand state management
│       └── i18n/        # Internationalization (en/es)
├── Logo/                # Brand assets
├── journal/             # Development journal
├── run.sh               # Development launcher
└── test.sh              # Test runner
```

> **Note:** Processed images are stored on the backend filesystem (`Backend/storage/`). No external database required.

---

## 🌐 Internationalization

KromaFlow ships with **English** and **Spanish** out of the box. Switch languages from the settings panel in the app. Adding a new locale is as simple as creating a new JSON file in `frontend/src/i18n/locales/`.

---

## 📄 License

Distributed under the **MIT License**. See `LICENSE` for more information.

---

<p align="center">
  Built with ❤️ using React, FastAPI, and PyTorch
  <br />
<a href="https://github.com/quick-sigma/KromaFlow/issues">Report Bug</a> ·
<a href="https://github.com/quick-sigma/KromaFlow/issues">Request Feature</a>
</p>
