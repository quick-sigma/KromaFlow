---
name: iniciar-kromaflow
description: Iniciar, comprobar o cerrar KromaFlow (backend FastAPI con MCP en /mcp + frontend Vite) con scripts/start_system.py, verificando Python del venv, Node, puertos 55558/55559, logs y salud. Usar cuando el director pida «abre KromaFlow», «inicia KromaFlow», «arranca KromaFlow», «¿está abierto KromaFlow?», «cierra KromaFlow» o «usa el MCP kromaflow».
---

# iniciar-kromaflow — arrancar KromaFlow (UI + backend MCP)

KromaFlow es el editor y motor local de pipelines de imagen (`Backend/` FastAPI + MCP, `frontend/` React/Vite).
La capa MCP vive en el mismo proceso del backend en **http://127.0.0.1:55558/mcp** (Streamable HTTP)
y comparte cola, ajustes, almacenamiento y modelos con la interfaz.

## Cuándo usarla

- «Abre KromaFlow», «inicia KromaFlow», «arranca el sistema», «abre el editor de pipelines».
- «¿Está abierto KromaFlow?», «cierra KromaFlow».
- Antes de usar las herramientas MCP `kromaflow_*` si el backend aún no está corriendo.
- Después de cambiar dependencias, reiniciar el backend o limpiar procesos.

## Comando principal

```bash
cd /media/pyramidbuilder/AlmacenamientoPrincipal/Portafolio/KromaFlow
python3 scripts/start_system.py --status   # 1) ¿ya está abierto?
python3 scripts/start_system.py            # 2) inicia backend+MCP y frontend
# o solo backend/MCP (sin interfaz web):
python3 scripts/start_system.py --no-frontend
```

`scripts/start_system.py` solo usa la biblioteca estándar de Python 3. Él mismo busca:
- **Python del backend:** `--backend-python`, `KROMAFLOW_PYTHON`, `~/.venvs/kromaflow/bin/python`,
  `Backend/.venv/bin/python`, `.venv/bin/python`, `sys.executable`. Exige `fastapi`, `uvicorn`,
  `mcp`, `PIL` y `onnxruntime`.
- **Node >=22:** `--node-bin`, `KROMAFLOW_NODE_BIN`, `node` del PATH, `~/.nvm/versions/node/*/bin/node`,
  `/tmp/opencode/node24/bin/node`. Exige `frontend/node_modules/vite`.

### Opciones útiles

| Opción | Efecto |
|---|---|
| `--status` | Muestra `RUNNING`/`PARTIAL`/`STOPPED` con PIDs, URLs y salud; no lanza nada. |
| `--stop` | Cierra limpiamente backend y frontend iniciados por el script (SIGTERM y, si no responde, SIGKILL). |
| `--restart` | Detiene y vuelve a arrancar. |
| `--no-frontend` | Inicia solo backend/MCP (útil si solo se va a usar el MCP o el backend). |
| `--dry-run` | Muestra intérprete, Node, puertos, logs y espacio libre sin iniciar nada. |
| `--wait N` | Segundos máximos de espera de salud (def. 30). |
| `--min-free-mb N` | Espacio libre mínimo en `/` en MB (def. 512). |
| `--backend-python RUTA` / `--node-bin RUTA` | Fuerzan intérprete o binario/directorio de Node. |
| `--state-dir RUTA` | PIDs, `runtime.json` y logs (def. `~/.local/state/kromaflow`). |
| `--backend-port` / `--frontend-port` | Cambian puertos (def. 55558 / 55559). |
| `--open` | Abre `http://localhost:55559` en el navegador al arrancar. |

## Flujo paso a paso para el agente

1. **Comprobar estado** con `python3 scripts/start_system.py --status`.
   - Si dice `RUNNING` o `ALREADY_RUNNING`, **no lances otra instancia**: informa PIDs y URLs.
2. **Iniciar** con `python3 scripts/start_system.py` (o `--no-frontend`).
   - Éxito esperado:
     ```text
     STARTED backend pid=… url=http://127.0.0.1:55558 mcp=http://127.0.0.1:55558/mcp mcp_health=ok frontend pid=… url=http://localhost:55559 logs=…
     ```
   - **Frontend:** http://localhost:55559 · **API docs:** http://127.0.0.1:55558/docs
   - **MCP:** http://127.0.0.1:55558/mcp (registrado en OpenCode como servidor `kromaflow`, tools `kromaflow_*`)
   - PIDs/logs en `~/.local/state/kromaflow/` (`backend.log`, `frontend.log`, `runtime.json`).
3. **Si falla**, lee el error y el final del log correspondiente:

   | Mensaje | Causa / solución |
   |---|---|
   | `No se encontró un Python con fastapi, uvicorn, mcp...` | Instala dependencias en el venv: `uv venv --python 3.14 ~/.venvs/kromaflow && uv pip install --python ~/.venvs/kromaflow/bin/python -r Backend/requirements.txt` o pasa `--backend-python`. |
   | `Faltan dependencias del frontend` | `cd frontend && npm install` con Node >=22 (`--node-bin` si Node no está en PATH). |
   | `No se encontró Node.js >=22` | Usa `--node-bin /ruta/node` o instala Node 22/24. |
   | `No se encontró un Python...` / `poco espacio libre` | Libera espacio en `/` o ajusta `--min-free-mb` solo si es seguro. |
   | `El puerto 55558/55559 ya está ocupado` | Hay otro proceso (u otra instancia) usándolo: revisa con `--status`; no mates procesos ajenos. |
   | El backend arranca y muere | Mira `~/.local/state/kromaflow/backend.log`; corrige la causa (dependencia, import, base corrupta) y no reintentes en bucle. |
4. **Usar el MCP** (si está disponible en la sesión): llama primero a `overview` y sigue el flujo
   `list_steps`/`get_step` o `list_pipeline_examples` → `validate_pipeline` → `save_pipeline` →
   `process_image`/`process_batch` → `list_results`/`export_result`. Las operaciones destructivas
   (`delete_*`) exigen `confirm=true`. Si las tools `kromaflow_*` no aparecen en esta sesión de OpenCode,
   reinicia/recarga OpenCode una vez que el backend esté arriba (el MCP remoto se conecta al cargar la sesión).
   Los pasos de IA descargan modelos la primera vez y pueden tardar; el token HF se configura con `set_hf_token`.
5. **Cerrar** (solo si lo piden): `python3 scripts/start_system.py --stop` y confirma con `--status` → `STOPPED`.

## Reglas y cuidados

- **No dupliques instancias**: si `--status` reporta backend/frontend vivos, no lances otro.
- **No uses `--stop` a la ligera** ni mate procesos ajenos; el script solo para PIDs que coinciden con este repo.
- **MCP es local**: escucha en `127.0.0.1:55558/mcp`; no lo expongas a redes públicas. Opcionalmente restringe
  archivos con `KROMAFLOW_MCP_ROOTS` (rutas separadas por `:`).
- Los **resultados** viven en `Backend/storage/processed/` (ignorado por Git) y la **biblioteca MCP de pipelines**
  en `Backend/storage/pipelines.json`; la UI guarda sus pipelines en localStorage.
- Si el backend no responde pero el proceso vive, espera a que termine de importar (primer arranque ~2–4 s) y
  vuelve a comprobar con `--status`.
- Primera vez en una máquina: `python3 scripts/install_opencode.py` instala esta skill y registra el MCP.

## Archivos relacionados

- `scripts/start_system.py` — lanzador verificable (status/start/stop/dry-run).
- `scripts/install_opencode.py` — instala `iniciar-kromaflow` y registra `kromaflow` en `opencode.json`.
- `Backend/mcp_layer.py` + `Backend/main.py` — capa MCP (22 herramientas, 6 recursos) servida en `/mcp`.
- `docs/MCP.md` — referencia de herramientas, recursos, ejemplos y seguridad.
- Logs: `~/.local/state/kromaflow/backend.log` y `frontend.log`; runtime: `runtime.json`.
