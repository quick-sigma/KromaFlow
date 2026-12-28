# 🔮 KromaFlow — Motor Avanzado de Pipelines de Imagen

<p align="center">
  <img src="Logo/github-banner.png" alt="KromaFlow Banner" width="100%" style="border-radius: 8px;" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Tema-Abismo%20%7C%20Cian%20%7C%20Rosa-040b1d?style=for-the-badge&labelColor=7ee3ff" alt="Tema" />
  <img src="https://img.shields.io/badge/Enfoque-Procesamiento--por--Lotes-f25f5c?style=for-the-badge" alt="Lotes" />
  <img src="https://img.shields.io/badge/Editor-Basado--en--Nodos-7261a3?style=for-the-badge" alt="Nodos" />
  <img src="https://img.shields.io/badge/Stack-Python%20%7C%20React-7ee3ff?style=for-the-badge&labelColor=040b1d" alt="Stack" />
  <img src="https://img.shields.io/badge/IA-Real--ESRGAN%20%7C%20BRIA-ff6ba6?style=for-the-badge&labelColor=040b1d" alt="IA" />
</p>

<p align="center">
  <a href="README.md"><strong>🇬🇧 English version</strong></a>
</p>

---

## 🛠️ Estado del proyecto — actualización de mantenimiento (diciembre 2026)

KromaFlow retoma mantenimiento activo. La actualización de diciembre de 2026 renueva el stack y deja la suite de pruebas en verde:

- **Frontend:** React 19.3, Vite 8.4, TypeScript 7.1, Tailwind CSS 4.3, Framer Motion 15, i18next 27, Zustand 5.1 y Vitest 5.1. `jsdom` queda fijado en 30.1.x mientras Vitest 5.1 resuelve su compatibilidad con Blob de jsdom 31.
- **Backend:** FastAPI 0.168, Uvicorn 0.58, Pillow 13 (AVIF nativo), OpenCV 5.1, ONNX Runtime 1.32, `remove-ai-watermarks` 0.94.5, PyTorch 2.16, Transformers 4.57 (se mantiene en 4.x por `AutoModelForImageSegmentation`), NumPy 2.5.
- **Calidad:** **378 pruebas de backend (incluidas 13 de MCP) + 198 de frontend** en verde; lint y build de producción limpios; **flujo de CI** ejecuta pytest + lint + Vitest + build de Vite en cada push/PR.
- **Documentación y licencia:** se añadió el `LICENSE` MIT que faltaba, capturas nuevas, `requirements-dev.txt`, `docs/MCP.md` y `CHANGELOG.md`.
- **Capa MCP + OpenCode (v0.3.0):** servidor MCP Streamable HTTP en `http://127.0.0.1:55558/mcp` con 22 herramientas y 6 recursos, `scripts/start_system.py`, `scripts/install_opencode.py` y la skill `iniciar-kromaflow`.
- **Identidad visual Pyramidbuilder (v0.4.0):** paleta abismo/tinta/cian/rosa, fuentes propias Cormorant Garamond + Instrument Sans + JetBrains Mono, nueva marca geométrica y favicon, marcos de archivo/esquinas/grano y un campo de partículas interactivo que se vuelve flujos de datos cian/rosa mientras la cola procesa.
- **Editor de imagen + salida editable (v0.5.0):** **Rotate & Flip**, **Crop** (relación de aspecto, ancla, escala), **Color Adjust** (brillo, contraste, saturación, nitidez, escala de grises) y **salida WebP**; auto-orientación EXIF al cargar; anchos de SRCSet y tamaños de favicon editables en la UI con chips y valores personalizados (15 pasos en total).
- **Recetas de pipeline (v0.5.1):** el botón **Recetas** del editor lista las 8 recetas validadas desde `GET /api/pipeline-examples` (compartido con MCP), con pasos, títulos traducidos y confirmación antes de reemplazar el pipeline actual.
- **Cola controlable (v0.5.2):** cancela trabajos en cola (`DELETE /api/queue/jobs/{job_id}`), limpia el historial de terminados/fallidos/cancelados (`POST /api/queue/clear`), libera los bytes de imagen al abrirla o al fallar/cancelarse el trabajo, añade los eventos WebSocket `job_cancelled` / `queue_cleared`, un botón **Cancelar** en las filas en cola y **Limpiar terminados** en la barra de progreso.

Próximos pasos de mantenimiento: control de cola y biblioteca compartida (reintentos), entorno de IA (torch/transformers + ONNX GPU), pruebas E2E de navegador y plan de migración a Transformers 5.

## 📸 Capturas

| Espacio de trabajo: pipeline + resultados | Procesamiento: partículas + barra de cola |
|---|---|
| ![Espacio de trabajo de KromaFlow](docs/screenshots/es/workspace.webp) | ![KromaFlow procesando con partículas](docs/screenshots/es/processing.webp) |

| Configuración de paso | Biblioteca de pasos |
|---|---|
| ![Configuración del paso Resize](docs/screenshots/es/resize-config.webp) | ![Biblioteca de pasos del pipeline](docs/screenshots/es/step-library.webp) |

![Visor de imágenes procesadas](docs/screenshots/es/image-explorer.webp)

---

## 📖 Instrucciones de instalación

> 🧭 **¿Buscas una guía de instalación paso a paso?**  
> Consulta [**INSTALLATION-es.md**](INSTALLATION-es.md) para instrucciones detalladas sobre cómo instalar KromaFlow en **Windows**, **Linux** y **macOS**, incluyendo dependencias del sistema, configuración de GPU y solución de problemas.
>
> 🇬🇧 Prefer English? See [**INSTALLATION.md**](INSTALLATION.md).

---

## 🔌 Capa MCP (OpenCode) — v0.3.0

KromaFlow expone ahora su motor de pipelines, la cola compartida, resultados, ajustes y catálogo de pasos como **servidor MCP dentro del backend FastAPI** (mismo proceso; Streamable HTTP en `http://127.0.0.1:55558/mcp`, solo loopback):

- **22 herramientas + 6 recursos** (`kromaflow://guide`, `steps`, `pipelines`, `results`, `queue`, `settings`): crear/validar/guardar pipelines, ejecutar trabajos individuales, por lote o en cola, listar/exportar/borrar resultados y distribuciones, gestionar el token HF y descargar modelos inactivos.
- **Registro en OpenCode y skill:** `python3 scripts/install_opencode.py` copia la skill `iniciar-kromaflow` y registra el servidor MCP remoto `kromaflow` en `~/.config/opencode/opencode.json`.
- **Arranque/parada verificable:** `python3 scripts/start_system.py` inicia backend+MCP y Vite con chequeos de salud (`--status`, `--dry-run`, `--stop`, `--restart`, `--no-frontend`).
- Referencia completa (herramientas, recursos, formato de pipeline, seguridad y límites): [**docs/MCP.md**](docs/MCP.md).

---

## 🌌 Visión General

**KromaFlow** es un conjunto de procesamiento de imágenes de vanguardia que te permite diseñar, visualizar y ejecutar pipelines de imagen complejos mediante un editor intuitivo de arrastrar y soltar. Carga tus archivos, encadena operaciones en segundos y procesa lotes masivos con precisión de píxel perfecto.

Ya seas un desarrollador automatizando pipelines de assets o un diseñador que necesita lotes de salida consistentes, KromaFlow te brinda el poder del procesamiento de imágenes de grado profesional — sin necesidad de complejos comandos de terminal.

---

## ⚡ Características Principales

<p align="center">
  <table>
    <tr>
      <td align="center" width="33%">🎛️</td>
      <td align="center" width="33%">🧠</td>
      <td align="center" width="33%">🧼</td>
    </tr>
    <tr>
      <td align="center"><strong>Editor de Pipeline</strong></td>
      <td align="center"><strong>Superresolución con IA</strong></td>
      <td align="center"><strong>Eliminación Inteligente de Marcas de Agua</strong></td>
    </tr>
    <tr>
      <td>Diseña tu flujo de trabajo visualmente — arrastra, suelta y reordena los pasos, o parte de una receta lista. Ajusta los parámetros en tiempo real antes de ejecutar.</td>
      <td>Amplía imágenes a HD usando redes neuronales <strong>Real-ESRGAN</strong>. Enfoque nítido, sin artefactos, incluso en texturas complejas.</td>
      <td>Detección avanzada de canal alfa y fusión inversa para eliminar limpiamente marcas de agua, logotipos y texto superpuesto.</td>
    </tr>
    <tr>
      <td align="center" width="33%">📦</td>
      <td align="center" width="33%">🖼️</td>
      <td align="center" width="33%">📊</td>
    </tr>
    <tr>
      <td align="center"><strong>Exportación AVIF y Premium</strong></td>
      <td align="center"><strong>Eliminación de Fondos</strong></td>
      <td align="center"><strong>Gestor de Cola por Lotes</strong></td>
    </tr>
    <tr>
      <td>Codifica a <strong>AVIF</strong> (nativo de Pillow), <strong>WebP</strong>, PNG, JPEG o ICO, además de paquetes srcset y favicons. Reduce el tamaño de archivos sin sacrificar calidad.</td>
      <td>Elimina fondos con <strong>BRIA RMBG-1.4</strong>, un modelo transformador de última generación que se ejecuta localmente a través de HuggingFace.</td>
      <td>Monitorea el procesamiento masivo con una barra de progreso en vivo e informes por archivo en tiempo real. <em>Por Procesar</em> / <em>Procesadas</em> de un vistazo.</td>
    </tr>
    <tr>
      <td align="center" width="33%">🔄</td>
      <td align="center" width="33%">📐</td>
      <td align="center" width="33%">🌐</td>
    </tr>
    <tr>
      <td align="center"><strong>Rotar, Recortar y Color</strong></td>
      <td align="center"><strong>SRCSet y Favicons</strong></td>
      <td align="center"><strong>Internacionalización (i18n)</strong></td>
    </tr>
    <tr>
      <td>Ajustar, cubrir, estirar — redimensiona con resoluciones predefinidas o dimensiones personalizadas. Rota/voltea, recorta por relación de aspecto, ajusta brillo, contraste, saturación, nitidez o escala de grises y recorta bordes transparentes.</td>
      <td>Genera automáticamente conjuntos de imágenes responsivas (HTML <code>srcset</code>) y paquetes de favicons multiresolución. Elige los anchos y tamaños de icono en el editor.</td>
      <td>Soporte completo de inglés y español incluido. Añade más idiomas fácilmente mediante i18next.</td>
    </tr>
  </table>
</p>

---

## 🚀 Inicio Rápido

### Requisitos Previos

- **Python 3.14+** y **Node.js 22+**
- Un **token de HuggingFace** (para los modelos de IA) — [consigue uno gratis](https://huggingface.co/settings/tokens)

### 1. Clonar e Instalar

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

### 2. Iniciar Servidores de Desarrollo

```bash
# Desde la raíz del proyecto — inicia ambos servidores y abre el navegador
chmod +x run.sh && ./run.sh
```

O individualmente:

```bash
# Backend (puerto 55558)
cd Backend && source .venv/bin/activate && python main.py

# Frontend (puerto 55559)
cd frontend && npm run dev
```

### 3. Abrir la Aplicación

Navega a **http://localhost:55559** — verás el editor de pipelines de KromaFlow.

1. **Carga** una o más imágenes.
2. **Construye** tu pipeline añadiendo, reordenando y configurando pasos.
3. **Procesa** y observa cómo la cola de procesamiento trabaja con tus archivos.
4. **Descarga** los resultados individualmente o como un archivo ZIP.

---

## ⛔ No Desplegar — Solo Herramienta de Desarrollo

> **KromaFlow es una herramienta de desarrollo local, no una aplicación lista para producción.**

Este proyecto fue construido como una **utilidad personal/experimental** para procesamiento de imágenes por lotes en tu máquina local. **No está diseñado, probado ni endurecido** para su despliegue en Internet público o entornos de producción.

**Lo que falta para producción:**
- ❌ Sin autenticación ni gestión de usuarios
- ❌ Sin límite de tasa ni validación de solicitudes a escala
- ❌ Sin base de datos persistente (configuración en memoria, almacenamiento en sistema de archivos)
- ❌ Sin HTTPS, CSP ni cabeceras de seguridad por defecto
- ❌ Sin configuración de contenedorización u orquestación
- ❌ Sin registro de auditoría ni monitoreo

Úsalo en `localhost` para tus propios flujos de trabajo. Si necesitas procesamiento de imágenes de grado producción, explora soluciones SaaS especializadas o refuerza este código con autenticación, infraestructura y seguridad adecuadas antes de considerar el despliegue.

---

## 🧪 Ejecutar Pruebas

```bash
./test.sh
```

O manualmente:

```bash
# Pruebas del backend (instala las dependencias de desarrollo una vez: pytest)
cd Backend && source .venv/bin/activate && pip install -r requirements-dev.txt && pytest

# Pruebas del frontend
cd frontend && npm run test
```

---

## 🛠️ Stack Tecnológico

| Capa | Tecnología |
|---|---|
| **Frontend** | React 19, TypeScript, Vite 8, Tailwind CSS v4, Zustand, Framer Motion |
| **Backend** | Python 3.14, FastAPI, Uvicorn, Pillow, OpenCV |
| **IA/ML** | Real-ESRGAN, BRIA RMBG-1.4, PyTorch, ONNX Runtime |
| **Formatos de Salida** | PNG, JPEG, AVIF, ICO, WebP |
| **Distribución** | HTML SRCSet, Paquetes de favicons, Archivos ZIP |
| **MCP** | Python MCP SDK 1.30 (FastMCP), Streamable HTTP `/mcp`, 22 herramientas + 6 recursos |

---

## 📁 Estructura del Proyecto

```
kromaflow/
├── .github/workflows/ci.yml # CI: pytest + lint + vitest + build
├── Backend/                 # Motor de procesamiento FastAPI
│   ├── main.py              # Servidor API + Cola WebSocket
│   ├── step.py              # Abstracción de pasos del pipeline
│   ├── steps_config.py      # Todos los pasos registrados del pipeline
│   ├── image_io.py          # Decodificación + auto-orientación EXIF
│   ├── resize_step.py       # Operaciones de redimensión
│   ├── adjust_step.py       # Auto-recorte por alfa (bordes transparentes)
│   ├── rotate_flip_step.py  # Rotate & Flip
│   ├── crop_step.py         # Recorte por relación de aspecto (ancla + escala)
│   ├── color_step.py        # Brillo/contraste/saturación/nitidez/escala de grises
│   ├── bg_removal.py        # Eliminación de fondos (modelo BRIA)
│   ├── real_esrgan_step.py  # Superresolución con IA
│   ├── watermark_remover.py # Eliminación de marcas de agua
│   ├── srcset_distribution.py  # Conjuntos de imágenes responsivas
│   ├── favicon_distribution.py # Generación de favicons
│   └── tests/               # Suite de pruebas pytest
├── frontend/                # UI React + Vite
│   └── src/
│       ├── components/      # Componentes de la interfaz
│       ├── stores/          # Gestión de estado con Zustand
│       └── i18n/            # Internacionalización (en/es)
├── Logo/                    # Recursos de marca
├── journal/                 # Bitácora de desarrollo
├── run.sh                   # Lanzador de desarrollo
└── test.sh                  # Ejecutor de pruebas
```

> **Nota:** Las imágenes procesadas se almacenan en el sistema de archivos del backend (`Backend/storage/`). No se requiere base de datos externa.

---

## 🌐 Internacionalización

KromaFlow incluye **inglés** y **español** listos para usar. Cambia de idioma desde el panel de configuración en la aplicación. Añadir un nuevo idioma es tan simple como crear un nuevo archivo JSON en `frontend/src/i18n/locales/`.

---

## 📄 Licencia

Distribuido bajo la **Licencia MIT**. Consulta el archivo `LICENSE` para más información.

---

<p align="center">
  Construido con ❤️ usando React, FastAPI y PyTorch
  <br />
  <a href="https://github.com/quick-sigma/KromaFlow/issues">Reportar un Error</a> ·
  <a href="https://github.com/quick-sigma/KromaFlow/issues">Solicitar una Característica</a>
</p>
