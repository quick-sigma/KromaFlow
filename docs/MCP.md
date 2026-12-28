# Capa MCP de KromaFlow

KromaFlow expone su motor de pipelines, su cola, sus resultados y sus ajustes como
**herramientas MCP** (`kromaflow`) para que OpenCode u otro cliente MCP cree, valide,
guarde y ejecute pipelines de imagen sin salir de la conversación.

La capa MCP vive **dentro del mismo proceso FastAPI** del backend y se sirve por
**Streamable HTTP** en `http://127.0.0.1:55558/mcp` (solo loopback, sin puertos
adicionales). Al compartir proceso con la API y la UI, comparte con ellas la cola de
procesamiento, los ajustes en memoria, los modelos cargados, la metadata y el
almacenamiento de resultados.

```
OpenCode ──Streamable HTTP /mcp──▶ FastAPI (Backend/main.py)
   │                                  ├── mcp_layer.py  (FastMCP 1.30, 22 tools + 6 resources)
   │                                  ├── catálogo de pasos (step.py + steps_config.py)
Frontend React/Vite ──REST + /ws──▶  ├── cola compartida (queue_manager.py)
                                     ├── biblioteca MCP  → Backend/storage/pipelines.json
                                     └── resultados      → Backend/storage/processed/
```

## 1. Instalación y registro en OpenCode

```bash
cd /media/pyramidbuilder/AlmacenamientoPrincipal/Portafolio/KromaFlow
# Dependencias del backend (incluye mcp==1.30.0)
python3 -m venv ~/.venvs/kromaflow
~/.venvs/kromaflow/bin/pip install -r Backend/requirements.txt

# Instala la skill iniciar-kromaflow y registra el MCP en ~/.config/opencode/opencode.json
python3 scripts/install_opencode.py
```

El instalador (idempotente, con respaldo del `opencode.json`):

1. Copia `skills/iniciar-kromaflow/` a `~/.config/opencode/skills/`.
2. Registra el servidor MCP remoto:
   ```json
   "kromaflow": {
     "type": "remote",
     "url": "http://127.0.0.1:55558/mcp",
     "enabled": true
   }
   ```
3. Opciones: `--dry-run`, `--config`, `--skills-dir`, `--url`, `--no-skills`, `--no-mcp`.

**Importante:** como el MCP lo sirve el backend, este debe estar iniciado para que
OpenCode pueda llamar a las herramientas. Usa la skill `iniciar-kromaflow` o:

```bash
python3 scripts/start_system.py --status
python3 scripts/start_system.py              # backend+MCP + frontend
python3 scripts/start_system.py --no-frontend # solo backend/MCP
python3 scripts/start_system.py --stop
```

Si OpenCode ya estaba abierto cuando arrancaste el backend, reinícialo o recarga sus
servidores MCP para que aparezcan las herramientas `kromaflow_*`. Prueba primero
`overview` (en Code Mode: `tools["kromaflow"].overview({})` o el nombre que asigne OpenCode).

## 2. Herramientas (22)

### Contexto, catálogo y creación

| Herramienta | Qué hace |
|---|---|
| `overview()` | Estado general: rutas, catálogo, cola, resultados, ajustes, modelos cargados, seguridad y flujo recomendado. **Empieza aquí.** |
| `list_steps(variant=None, query=None)` | Lista los 15 pasos registrados con su JSON Schema. Filtra por `processor`, `output_formatter`, `distribution` o texto. |
| `get_step(step_id)` | Esquema completo, configuración por defecto y ejemplo de un paso. |
| `list_pipeline_examples()` | Recetas listas: `web_avif`, `responsive_srcset`, `favicon_package`, `watermark_removal_avif`, `ai_upscale_avif`, `background_removal_png`, `webp_edit_export`, `square_avatar_webp`. La misma lista (validada) se sirve en `GET /api/pipeline-examples` para el diálogo **Recetas** de la UI. |
| `validate_pipeline(steps)` | Valida orden, step_ids y configuración sin ejecutar. Devuelve `valid`, `normalizedSteps` y resumen (o `error`). |
| `save_pipeline(name, steps, description="", overwrite=false)` | Crea/actualiza un pipeline con nombre en la biblioteca del backend. |
| `list_pipelines(query=None)` | Lista los pipelines guardados (resumen, pasos, timestamps). |
| `get_pipeline(pipeline_id)` | Obtiene un pipeline por id o nombre exacto, con sus `steps`. |
| `delete_pipeline(pipeline_id, confirm=false)` | Borra un pipeline guardado; exige `confirm=true`. |

### Ejecución y cola

| Herramienta | Qué hace |
|---|---|
| `process_image(image_path, steps=None, pipeline_id=None, output_path=None, overwrite=false)` | Procesa una imagen local de forma síncrona y guarda el resultado. `output_path` puede ser archivo o directorio (con barra final o existente). |
| `process_batch(image_paths=None, input_dir=None, steps=None, pipeline_id=None, output_dir=None, overwrite=false, recursive=false, timeout_seconds=300)` | Encola un lote (lista y/o carpeta) en la cola compartida, espera y copia resultados a `output_dir`. |
| `enqueue_images(image_paths=None, input_dir=None, steps=None, pipeline_id=None, recursive=false)` | Encola imágenes y devuelve `jobId`s sin esperar (los trabajos se ven en la UI). |
| `get_queue_status(include_jobs=true, limit=50)` | Estadísticas de la cola y últimos trabajos (con resultado si ya terminaron). |
| `wait_for_jobs(job_ids, timeout_seconds=120)` | Espera a que los trabajos terminen (`completed`/`failed`) o expire el timeout. |

La cola compartida también expone REST para la UI: `DELETE /api/queue/jobs/{job_id}` (cancela un trabajo en cola) y `POST /api/queue/clear` (limpia terminados, fallidos y cancelados); ambos emiten eventos WebSocket (`job_cancelled`, `queue_cleared`).

### Resultados, distribución y ajustes

| Herramienta | Qué hace |
|---|---|
| `list_results(limit=50, offset=0, query=None)` | Lista imágenes procesadas y distribuciones (ZIP) con ruta en disco y URL de descarga. |
| `get_result(result_id)` | Detalle de un resultado o distribución por id. |
| `export_result(result_id, output_path, overwrite=false)` | Copia un resultado (imagen o ZIP) a una ruta local. |
| `delete_result(result_id, confirm=false)` | Borra un resultado/distribución; exige `confirm=true`. |
| `get_settings()` | Token HF configurado (booleano), modelos cargados, límite de subida y nº de pasos. Nunca devuelve el token. |
| `set_hf_token(token)` | Configura el token de Hugging Face en memoria (para descargar modelos). |
| `clear_hf_token()` | Borra el token de Hugging Face de la memoria. |
| `unload_idle_models()` | Descarga modelos de IA inactivos de la RAM (se recargan al usarse). |

## 3. Recursos MCP

- `kromaflow://guide` — guía operativa (reglas, ejemplos, límites y seguridad).
- `kromaflow://steps` — catálogo de pasos (JSON).
- `kromaflow://pipelines` — biblioteca de pipelines guardados (JSON).
- `kromaflow://results` — resultados procesados y distribuciones (JSON).
- `kromaflow://queue` — estado de la cola compartida (JSON).
- `kromaflow://settings` — ajustes efectivos sin secretos (JSON).

## 4. Formato de pipeline

Un pipeline es una lista JSON de pasos `{"step_id": "...", "config": {...}}`:

```json
[
  {"step_id": "resize", "config": {"preset": "1920x1080", "mode": "fit"}},
  {"step_id": "adjust", "config": {"padding": 4}},
  {"step_id": "avif_fmt", "config": {"quality": 85}},
  {"step_id": "srcset_dist", "config": {"sizes": [320, 640, 1280]}}
]
```

Reglas que valida `Pipeline`/`validate_pipeline`:

1. Al menos un **processor** y exactamente un **output_formatter**.
2. Los **distribution** van después del formateador de salida.
3. Los pasos con `is_base_node=true` (como `wm_remover`) van primero; como máximo uno.
4. Los pasos `repeatable=true` (como `resize`) pueden repetirse con distinta configuración.
5. Cada `config` se valida contra el modelo Pydantic del paso; `get_step` expone el JSON Schema y los valores por defecto.

Pasos actuales (15): `resize`, `adjust` (auto-crop por alfa), `rotate_flip`, `crop`,
`color_adjust`, `bg_removal` (BRIA RMBG-1.4), `real_esrgan`, `wm_remover`, `avif_fmt`,
`png_fmt`, `jpeg_fmt`, `ico_fmt`, `webp_fmt`, `srcset_dist`, `favicon_dist`.

Formatos de entrada: PNG, JPEG, WebP, AVIF, GIF, BMP, TIFF (según Pillow); máximo
50 MB por archivo. La orientación EXIF se corrige automáticamente al cargar. Salidas:
PNG, JPEG, AVIF, WebP, ICO y paquetes ZIP de srcset/favicons.

## 5. Flujo recomendado

```text
overview()
  → list_steps() / get_step(id) / list_pipeline_examples()
  → validate_pipeline(steps)
  → save_pipeline("Web AVIF", steps)
  → process_image("foto.png", pipeline_id="Web AVIF", output_path="salida.avif")
    o process_batch(input_dir="fotos/", pipeline_id="Web AVIF", output_dir="out/")
  → list_results() / export_result(id, "ruta")
  → delete_result(id, confirm=true) si procede
```

Para trabajos largos o integración con la UI: `enqueue_images(...)` y luego
`wait_for_jobs(jobIds)` o `get_queue_status()`.

## 6. Seguridad y límites

- **Solo loopback:** el backend y `/mcp` escuchan en `127.0.0.1`; no hay autenticación.
  No expongas el puerto 55558 a redes públicas.
- **Rutas locales:** las herramientas leen/escriben archivos del usuario. Puedes
  restringir el acceso con `KROMAFLOW_MCP_ROOTS=/ruta/permitida:/otra/ruta`; si se define,
  cualquier ruta fuera de esas raíces se rechaza.
- **Destructivo:** `delete_pipeline` y `delete_result` requieren `confirm=true`.
- **Token HF:** `set_hf_token` lo guarda solo en memoria del proceso (no en disco) y
  nunca se devuelve por MCP ni por la API.
- **Estado en memoria vs. disco:** los resultados y la biblioteca de pipelines persisten
  en `Backend/storage/`; la cola, los ajustes y los modelos cargados se reinician con el
  backend. La UI guarda sus pipelines propios en `localStorage` (la biblioteca del MCP
  es independiente por ahora).
- **Pasos de IA:** `real_esrgan`, `bg_removal` y `wm_remover` pueden descargar modelos
  la primera vez y tardar varios minutos. `real_esrgan` usa ONNX Runtime; `bg_removal`
  requiere `torch` + `transformers` instalados y modelos de Hugging Face; sin ellos el
  paso falla con un error controlado. El resto de pasos funciona sin GPU ni modelos.
- **Un solo worker:** la cola y los metadatos viven en el proceso; no ejecutes uvicorn
  con múltiples workers.

## 7. Pruebas

```bash
cd Backend && .venv/bin/python -m pytest tests/test_mcp.py -q
# Cobertura: catálogo/validación, biblioteca de pipelines, proceso síncrono,
# distribuciones, export/delete, ajustes, KROMAFLOW_MCP_ROOTS, y una prueba real
# Streamable HTTP /mcp con uvicorn + cliente MCP (cola compartida, batch y recursos).
```

Prueba manual con cliente MCP:

```python
import asyncio, json
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client("http://127.0.0.1:55558/mcp") as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            res = await s.call_tool("overview", {})
            print(json.loads(res.content[0].text))

asyncio.run(main())
```
