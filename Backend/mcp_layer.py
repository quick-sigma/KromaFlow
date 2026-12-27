"""Capa MCP de KromaFlow (backend).

Expone el motor de pipelines, la biblioteca de pipelines, la cola de
procesamiento, los resultados, los ajustes y el catálogo de pasos como
herramientas MCP. Se sirve en el mismo proceso FastAPI en `/mcp`
(Streamable HTTP, loopback) para compartir estado con la interfaz:
colas, ajustes en memoria, modelos cargados, resultados y metadatos.

El servidor no debe exponerse fuera de 127.0.0.1. Las herramientas que
leen o escriben archivos locales aceptan rutas del usuario; se puede
restringir su alcance con la variable de entorno `KROMAFLOW_MCP_ROOTS`
(rutas separadas por `:`).
"""
from __future__ import annotations

import asyncio
import json
import mimetypes
import os
import shutil
import threading
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from starlette.datastructures import Headers, UploadFile

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".gif", ".bmp", ".tif", ".tiff"}
_CONTENT_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
}

PIPELINE_EXAMPLES: dict[str, dict[str, Any]] = {
    "web_avif": {
        "description": "Redimensiona a 1920×1080 (fit) y exporta AVIF calidad 85.",
        "steps": [
            {"step_id": "resize", "config": {"preset": "1920x1080", "mode": "fit"}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
        ],
    },
    "responsive_srcset": {
        "description": "Genera un set responsive AVIF + HTML srcset + manifest dentro de un ZIP.",
        "steps": [
            {"step_id": "resize", "config": {"preset": "1920x1080", "mode": "fit"}},
            {"step_id": "avif_fmt", "config": {"quality": 82}},
            {"step_id": "srcset_dist", "config": {"sizes": [320, 640, 1280]}},
        ],
    },
    "favicon_package": {
        "description": "Recorta a cuadrado, exporta PNG y arma un paquete ZIP de favicons + HTML.",
        "steps": [
            {"step_id": "adjust", "config": {"preserve_square": True}},
            {"step_id": "png_fmt", "config": {"quality": 6}},
            {"step_id": "favicon_dist", "config": {}},
        ],
    },
    "watermark_removal_avif": {
        "description": "Quita marcas de agua Gemini/Nano Banana (si remove-ai-watermarks está instalado) y exporta AVIF.",
        "steps": [
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
        ],
    },
    "ai_upscale_avif": {
        "description": "Superresolución 2× con Real-ESRGAN (ONNX Runtime; descarga el modelo la primera vez) y salida AVIF.",
        "steps": [
            {"step_id": "real_esrgan", "config": {"scale": 2}},
            {"step_id": "avif_fmt", "config": {"quality": 88}},
        ],
    },
    "background_removal_png": {
        "description": "Remoción de fondo con BRIA RMBG-1.4 (requiere torch + transformers instalados y modelos) y salida PNG.",
        "steps": [
            {"step_id": "bg_removal", "config": {}},
            {"step_id": "png_fmt", "config": {"quality": 6}},
        ],
    },
    "webp_edit_export": {
        "description": "Rota/voltea, recorta a 16:9, ajusta color y exporta WebP calidad 85.",
        "steps": [
            {"step_id": "rotate_flip", "config": {"angle": 0, "flip_horizontal": False, "flip_vertical": False}},
            {"step_id": "crop", "config": {"aspect": "16:9", "anchor": "center", "scale": 100}},
            {"step_id": "color_adjust", "config": {"brightness": 0, "contrast": 10, "saturation": 10, "sharpness": 15, "grayscale": False}},
            {"step_id": "webp_fmt", "config": {"quality": 85}},
        ],
    },
    "square_avatar_webp": {
        "description": "Recorte cuadrado centrado y salida WebP para avatares o miniaturas.",
        "steps": [
            {"step_id": "crop", "config": {"aspect": "1:1", "anchor": "center", "scale": 100}},
            {"step_id": "webp_fmt", "config": {"quality": 90}},
        ],
    },
}

_guide_cache: str | None = None
_pipeline_lock = threading.RLock()


# ── Backend / helpers ────────────────────────────────────────────────────────


def _backend():
    """Import perezoso de main para evitar ciclos de importación."""
    import main as backend  # noqa: PLC0415

    return backend


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json_dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def _resolve_fs_path(raw: str, mode: Literal["read", "write"] = "read") -> Path:
    if not isinstance(raw, str) or not raw.strip():
        raise ToolError("La ruta no puede estar vacía.")
    path = Path(raw).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    try:
        path = path.resolve(strict=False)
    except OSError as exc:
        raise ToolError(f"Ruta inválida: {raw} ({exc})") from exc
    roots_raw = os.environ.get("KROMAFLOW_MCP_ROOTS", "").strip()
    if roots_raw:
        roots: list[Path] = []
        for item in roots_raw.split(os.pathsep):
            if not item.strip():
                continue
            try:
                roots.append(Path(item).expanduser().resolve())
            except OSError:
                continue
        if roots and not any(path == root or root in path.parents for root in roots):
            allowed = ", ".join(str(r) for r in roots)
            raise ToolError(f"Ruta fuera de KROMAFLOW_MCP_ROOTS ({allowed}): {path}")
    return path


def _content_type_for(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in _CONTENT_TYPES:
        return _CONTENT_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(str(path))
    return guessed or "application/octet-stream"


def _read_image_file(image_path: str) -> tuple[Path, bytes, str]:
    backend = _backend()
    path = _resolve_fs_path(image_path, "read")
    if not path.is_file():
        raise ToolError(f"Archivo no encontrado: {path}")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ToolError(f"No se pudo leer {path}: {exc}") from exc
    if size > backend.MAX_UPLOAD_BYTES:
        limit_mb = backend.MAX_UPLOAD_BYTES // (1024 * 1024)
        raise ToolError(f"Imagen demasiado grande ({size} bytes; máximo {limit_mb} MB): {path}")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ToolError(f"No se pudo leer {path}: {exc}") from exc
    return path, data, _content_type_for(path)


def _make_upload(data: bytes, filename: str, content_type: str) -> UploadFile:
    return UploadFile(
        file=BytesIO(data),
        filename=filename,
        headers=Headers({"content-type": content_type}),
    )


def _collect_image_paths(
    image_paths: list[str] | None,
    input_dir: str | None,
    recursive: bool = False,
) -> list[Path]:
    collected: list[Path] = []
    seen: set[str] = set()

    def add(path: Path) -> None:
        key = str(path)
        if key not in seen:
            seen.add(key)
            collected.append(path)

    if image_paths:
        for item in image_paths:
            if not isinstance(item, str) or not item.strip():
                raise ToolError("Cada ruta de image_paths debe ser una cadena no vacía.")
            add(_resolve_fs_path(item, "read"))
    if input_dir:
        directory = _resolve_fs_path(input_dir, "read")
        if not directory.is_dir():
            raise ToolError(f"input_dir no es un directorio: {directory}")
        iterator = directory.rglob("*") if recursive else directory.iterdir()
        for candidate in sorted(iterator, key=lambda p: str(p)):
            if candidate.is_file() and candidate.suffix.lower() in IMAGE_SUFFIXES:
                try:
                    add(candidate.resolve())
                except OSError:
                    continue
    if not collected:
        raise ToolError("No se encontraron imágenes (indica image_paths o input_dir con extensiones soportadas).")
    return collected


# ── Pipeline validation & library ────────────────────────────────────────────


def _compile_pipeline(raw: Any) -> tuple[tuple[Any, list[dict[str, Any]]] | None, str | None]:
    """Valida una definición de pipeline. Devuelve ((Pipeline, pasos normalizados), error)."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as exc:
            return None, f"JSON inválido en steps: {exc}"
    if not isinstance(raw, list) or not raw:
        return None, "steps debe ser un arreglo JSON no vacío de objetos {'step_id','config'}."
    try:
        import steps_config  # noqa: F401, PLC0415  # registra los pasos disponibles
        from step import Pipeline, _step_id_map  # noqa: PLC0415
    except Exception as exc:  # pragma: no cover - defensive
        return None, f"No se pudo cargar el registro de pasos: {exc}"

    steps: list[Any] = []
    normalized: list[dict[str, Any]] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            return None, f"Paso #{i + 1}: debe ser un objeto con 'step_id' y 'config'."
        step_id = item.get("step_id")
        if not isinstance(step_id, str) or not step_id:
            return None, f"Paso #{i + 1}: falta 'step_id'."
        cls = _step_id_map.get(step_id)
        if cls is None:
            available = ", ".join(sorted(_step_id_map))
            return None, f"Paso #{i + 1}: step_id desconocido {step_id!r}. Disponibles: {available}."
        raw_config = item.get("config", {})
        if raw_config is None:
            raw_config = {}
        if not isinstance(raw_config, dict):
            return None, f"Paso #{i + 1} ({step_id}): 'config' debe ser un objeto JSON."
        try:
            instance = cls()
        except Exception as exc:
            return None, f"Paso {step_id!r} no disponible en este entorno: {exc}"
        try:
            validated = instance.config_schema(**raw_config)
            config = validated.model_dump(mode="json")
        except Exception as exc:
            return None, f"Config inválida para {step_id!r}: {exc}"
        steps.append(instance)
        normalized.append({"step_id": step_id, "config": config})

    try:
        pipeline = Pipeline(steps)
    except ValueError as exc:
        return None, f"Pipeline inválido: {exc}"
    return (pipeline, normalized), None


def _pipeline_path() -> Path:
    backend = _backend()
    return Path(backend.STORAGE_DIR).parent / "pipelines.json"


def _load_pipeline_store() -> dict[str, Any]:
    path = _pipeline_path()
    if not path.exists():
        return {"version": 1, "pipelines": []}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ToolError(f"No se pudo leer la biblioteca de pipelines ({path}): {exc}") from exc
    if isinstance(raw, list):
        return {"version": 1, "pipelines": [p for p in raw if isinstance(p, dict)]}
    if not isinstance(raw, dict) or not isinstance(raw.get("pipelines"), list):
        raise ToolError(f"Biblioteca de pipelines corrupta o con formato inválido: {path}")
    return raw


def _write_pipeline_store(data: dict[str, Any]) -> None:
    path = _pipeline_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    tmp.write_text(_json_dumps(data) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _pipeline_step_summary(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    backend = _backend()
    out: list[dict[str, Any]] = []
    for item in steps:
        step_id = item.get("step_id") if isinstance(item, dict) else None
        cls = backend._step_id_map.get(step_id) if step_id else None
        name = None
        variant = None
        if cls is not None:
            try:
                info = cls().info()
                name, variant = info.name, info.variant.value
            except Exception:
                pass
        out.append({"step_id": step_id, "name": name, "variant": variant})
    return out


def _pipeline_brief(record: dict[str, Any]) -> dict[str, Any]:
    steps = record.get("steps") if isinstance(record.get("steps"), list) else []
    return {
        "id": record.get("id"),
        "name": record.get("name"),
        "description": record.get("description", ""),
        "stepCount": len(steps),
        "steps": _pipeline_step_summary(steps),
        "createdAt": record.get("createdAt"),
        "updatedAt": record.get("updatedAt"),
    }


def _find_pipeline(identifier: str) -> dict[str, Any] | None:
    if not isinstance(identifier, str) or not identifier.strip():
        return None
    key = identifier.strip().lower()
    store = _load_pipeline_store()
    for rec in store["pipelines"]:
        if not isinstance(rec, dict):
            continue
        if str(rec.get("id", "")).lower() == key or str(rec.get("name", "")).lower() == key:
            return rec
    return None


def _require_pipeline(identifier: str) -> dict[str, Any]:
    record = _find_pipeline(identifier)
    if record is None:
        raise ToolError(f"Pipeline guardado no encontrado: {identifier!r}. Usa list_pipelines().")
    return record


def _resolve_steps(
    steps: list[dict[str, Any]] | str | None,
    pipeline_id: str | None,
) -> list[dict[str, Any]]:
    if pipeline_id is not None:
        if steps not in (None, ""):
            raise ToolError("Usa steps o pipeline_id, pero no ambos.")
        record = _require_pipeline(pipeline_id)
        raw: Any = record.get("steps")
    elif steps is not None:
        raw = steps
    else:
        raise ToolError("Debes indicar steps (lista/JSON) o pipeline_id (pipeline guardado).")
    compiled, error = _compile_pipeline(raw)
    if error or compiled is None:
        raise ToolError(error or "Pipeline inválido.")
    return compiled[1]


def _define_pipeline_examples_checked() -> dict[str, Any]:
    examples: dict[str, Any] = {}
    for key, ex in PIPELINE_EXAMPLES.items():
        _, error = _compile_pipeline(ex["steps"])
        examples[key] = {**ex, "valid": error is None}
        if error:
            examples[key]["validationError"] = error
    return examples


def pipeline_examples_payload() -> dict[str, Any]:
    """Recetas de pipelines validadas (compartidas por el MCP y la API REST)."""
    return {
        "total": len(PIPELINE_EXAMPLES),
        "examples": _define_pipeline_examples_checked(),
    }


# ── Result storage helpers ───────────────────────────────────────────────────


def _describe_result(result_id: str) -> dict[str, Any] | None:
    backend = _backend()
    processed = backend._processed_metadata.get(result_id)
    if processed is not None:
        path = Path(backend.STORAGE_DIR) / f"{result_id}{processed.get('ext', '.bin')}"
        return {
            "id": result_id,
            "kind": "processed",
            "resultId": result_id,
            **processed,
            "storedPath": str(path),
            "exists": path.is_file(),
            "downloadUrl": f"/api/images/{result_id}/download",
        }
    distribution = backend._distribution_metadata.get(result_id)
    if distribution is not None:
        path = Path(backend.STORAGE_DIR) / f"{result_id}.zip"
        return {
            "id": result_id,
            "kind": "distribution",
            "distributionId": result_id,
            **distribution,
            "storedPath": str(path),
            "exists": path.is_file(),
            "downloadUrl": f"/api/distributions/{result_id}/download",
        }
    return None


def _result_source_path(result_id: str) -> tuple[Path, dict[str, Any]]:
    backend = _backend()
    processed = backend._processed_metadata.get(result_id)
    if processed is not None:
        path = Path(backend.STORAGE_DIR) / f"{result_id}{processed.get('ext', '.bin')}"
        if not path.is_file():
            raise ToolError(f"Archivo del resultado no encontrado en disco: {path}")
        return path, processed
    distribution = backend._distribution_metadata.get(result_id)
    if distribution is not None:
        path = Path(backend.STORAGE_DIR) / f"{result_id}.zip"
        if not path.is_file():
            raise ToolError(f"Archivo de la distribución no encontrado en disco: {path}")
        return path, distribution
    raise ToolError(f"Resultado no encontrado: {result_id}. Usa list_results().")


def _prepare_output_target(output_path: str, default_name: str, overwrite: bool) -> Path:
    raw = str(output_path)
    is_dir_hint = raw.endswith(("/", os.sep))
    target = _resolve_fs_path(raw, "write")
    if target.exists() and target.is_dir():
        target = target / default_name
    elif is_dir_hint:
        target.mkdir(parents=True, exist_ok=True)
        target = target / default_name
    if target.exists() and target.is_dir():
        target = target / default_name
    if target.exists() and not overwrite:
        raise ToolError(f"El destino ya existe: {target} (usa overwrite=true para reemplazarlo).")
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def _safe_filename(name: str, fallback: str) -> str:
    candidate = Path(str(name or fallback)).name.strip()
    return candidate or fallback


def _copy_result_to(result_id: str, output_path: str, overwrite: bool = False) -> dict[str, Any]:
    source, meta = _result_source_path(result_id)
    default_name = _safe_filename(
        meta.get("displayName") or meta.get("originalName") or source.name,
        source.name,
    )
    target = _prepare_output_target(output_path, default_name, overwrite)
    shutil.copy2(source, target)
    return {
        "resultId": result_id,
        "storedPath": str(source),
        "outputPath": str(target),
        "size": target.stat().st_size,
        "overwritten": bool(overwrite),
    }


def _enrich_sync_result(result: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(result)
    result_id = enriched.get("resultId")
    if isinstance(result_id, str):
        stored = _describe_result(result_id)
        if stored:
            enriched["stored"] = stored
    primary = enriched.get("primaryImage")
    if isinstance(primary, dict) and isinstance(primary.get("resultId"), str):
        primary_stored = _describe_result(primary["resultId"])
        if primary_stored:
            enriched["primaryImageStored"] = primary_stored
    image_id = primary.get("resultId") if isinstance(primary, dict) else result_id
    descriptor = _describe_result(image_id) if isinstance(image_id, str) else None
    if descriptor and descriptor.get("exists") and str(descriptor.get("type", "")).startswith("image/"):
        try:
            from PIL import Image  # noqa: PLC0415

            with Image.open(descriptor["storedPath"]) as im:
                enriched["dimensions"] = {"width": im.width, "height": im.height}
        except Exception:
            pass
    return enriched


def _job_view(job_id: str) -> dict[str, Any] | None:
    backend = _backend()
    qm = backend._get_queue_manager()
    job = qm.get_job(job_id)
    if job is None:
        return None
    data = job.to_dict()
    if job.result_id:
        stored = _describe_result(job.result_id)
        if stored:
            data["result"] = stored
    return data


async def _enqueue_paths(
    paths: list[Path],
    steps_data: list[dict[str, Any]],
    tolerate_errors: bool,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    backend = _backend()
    enqueued: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    from fastapi import HTTPException  # noqa: PLC0415

    for raw_path in paths:
        try:
            path = _resolve_fs_path(str(raw_path), "read")
            _, data, content_type = _read_image_file(str(path))
            upload = _make_upload(data, path.name, content_type)
            response = await backend.enqueue_for_processing(
                image=upload,
                pipeline=json.dumps(steps_data),
            )
            enqueued.append({
                "jobId": response["jobId"],
                "status": response.get("status", "enqueued"),
                "imagePath": str(path),
                "originalName": path.name,
                "size": len(data),
            })
        except ToolError as exc:
            if not tolerate_errors:
                raise
            failed.append({"imagePath": str(raw_path), "status": "failed", "error": str(exc)})
        except HTTPException as exc:
            message = exc.detail if isinstance(exc.detail, str) else _json_dumps(exc.detail)
            if not tolerate_errors:
                raise ToolError(f"No se pudo encolar {raw_path}: {message}") from exc
            failed.append({"imagePath": str(raw_path), "status": "failed", "error": message})
    return enqueued, failed


async def _wait_job_ids(job_ids: list[str], timeout_seconds: float) -> dict[str, Any]:
    backend = _backend()
    qm = backend._get_queue_manager()
    unique_ids: list[str] = []
    for jid in job_ids:
        if not isinstance(jid, str) or not jid.strip():
            raise ToolError("Cada jobId debe ser una cadena no vacía.")
        if jid not in unique_ids:
            unique_ids.append(jid)
    if not unique_ids:
        raise ToolError("job_ids no puede estar vacío.")
    for jid in unique_ids:
        if qm.get_job(jid) is None:
            raise ToolError(f"jobId desconocido: {jid}. Usa get_queue_status() para ver los trabajos actuales.")
    timeout = max(0.1, min(float(timeout_seconds), 900.0))
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    terminal = {"completed", "failed"}
    while True:
        jobs = [_job_view(jid) for jid in unique_ids]
        all_done = all(j is not None and j.get("status") in terminal for j in jobs)
        if all_done or loop.time() >= deadline:
            break
        await asyncio.sleep(0.2)
    jobs = [j for j in (_job_view(jid) for jid in unique_ids) if j is not None]
    done = all(j.get("status") in terminal for j in jobs)
    return {"done": done, "timedOut": not done, "jobs": jobs}


# ── Guide ────────────────────────────────────────────────────────────────────


def _guide_markdown() -> str:
    global _guide_cache
    if _guide_cache is not None:
        return _guide_cache
    examples = _json_dumps({
        name: {"description": ex["description"], "steps": ex["steps"]}
        for name, ex in PIPELINE_EXAMPLES.items()
    })
    sections = {
        "endpoint": "http://127.0.0.1:55558/mcp",
        "web": "http://localhost:55559",
        "api_docs": "http://127.0.0.1:55558/docs",
        "storage": "Backend/storage/processed (resultados) y Backend/storage/pipelines.json (biblioteca MCP).",
        "rules": [
            "Al menos un procesador (processor) y exactamente un formateador de salida (output_formatter).",
            "Los pasos de distribución (distribution) van después del formateador de salida.",
            "Los pasos con is_base_node=true (p. ej. wm_remover) deben ir primero; solo puede haber uno.",
            "Pasos repetibles (p. ej. resize) pueden aparecer varias veces con configuraciones propias.",
            "Cada paso se declara como {\"step_id\": \"...\", \"config\": {...}}; consulta list_steps/get_step para el JSON Schema.",
        ],
        "workflow": [
            "1. overview() para estado general y catálogo.",
            "2. list_steps()/get_step(id) para descubrir configuración; list_pipeline_examples() para recetas listas.",
            "3. validate_pipeline(steps) y guarda con save_pipeline(name, steps).",
            "4. Ejecuta con process_image(image_path, steps|pipeline_id, output_path) o en lote con process_batch(...).",
            "5. Inspecciona resultados con list_results()/get_result(id); cópialos con export_result(id, output_path).",
            "6. Para trabajos asíncronos usa enqueue_images(...) y luego wait_for_jobs(jobIds) / get_queue_status().",
        ],
        "examples": examples,
        "limits": [
            "Tamaño máximo de imagen de entrada: 50 MB (MAX_UPLOAD_BYTES).",
            "Formatos de imagen de entrada: PNG, JPEG, WebP, AVIF, GIF, BMP y TIFF según Pillow; GIF puede variar.",
            "Formatos de salida: PNG, JPEG, AVIF (Pillow 13 nativo), WebP e ICO; distribuciones: srcset y favicons (ZIP).",
            "Los pasos de IA (Real-ESRGAN, BRIA Background Removal, Watermark Remover) pueden descargar modelos y tardar la primera vez; requieren red/Hugging Face token y dependencias opcionales instaladas.",
            "El token de Hugging Face vive solo en memoria del backend y no se devuelve por MCP.",
        ],
        "security": [
            "MCP se sirve solo en loopback (127.0.0.1:55558/mcp); no lo expongas a redes públicas.",
            "Las herramientas leen/escriben rutas locales; puedes restringirlas con KROMAFLOW_MCP_ROOTS (separadas por ':').",
            "Las herramientas destructivas (delete_*) exigen confirm=true.",
        ],
    }
    _guide_cache = "# KromaFlow MCP — guía operativa\n\n" + _json_dumps(sections) + "\n"
    return _guide_cache


# ── FastMCP server ───────────────────────────────────────────────────────────


def build_server() -> FastMCP:
    mcp = FastMCP(
        "kromaflow",
        instructions=(
            "Capa MCP de KromaFlow, editor y motor local de pipelines de imagen. "
            "Empieza con overview; consulta list_steps/get_step o list_pipeline_examples; "
            "valida con validate_pipeline; guarda con save_pipeline; ejecuta con process_image "
            "(síncrono), process_batch o enqueue_images/wait_for_jobs (cola compartida con la UI). "
            "Gestiona resultados con list_results/get_result/export_result/delete_result y ajustes con "
            "get_settings/set_hf_token/clear_hf_token. Los pasos de IA descargan modelos la primera vez. "
            "Servidor local en 127.0.0.1: no lo expongas a redes públicas; delete_* exige confirm=true."
        ),
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
    )

    # ---------------------------------------------------------------- contexto
    @mcp.tool()
    def overview() -> dict[str, Any]:
        """Resumen inicial: estado, pasos disponibles, cola, resultados, ajustes y flujo recomendado."""
        backend = _backend()
        qm = backend._get_queue_manager()
        info_list = backend.get_registered_steps()
        saved = _load_pipeline_store()["pipelines"]
        loaded_models = [m.value for m in backend.ModelManager.get_instance().loaded_models]
        settings = backend.Settings.get_instance()
        roots = os.environ.get("KROMAFLOW_MCP_ROOTS", "").strip()
        return {
            "sistema": "KromaFlow",
            "mcp": "kromaflow",
            "mcpUrl": "http://127.0.0.1:55558/mcp",
            "webUrl": "http://localhost:55559",
            "apiDocs": "http://127.0.0.1:55558/docs",
            "storageDir": str(backend.STORAGE_DIR),
            "pipelinesFile": str(_pipeline_path()),
            "steps": {
                "count": len(info_list),
                "ids": [s.id for s in info_list],
                "byVariant": {
                    variant: [s.id for s in info_list if s.variant.value == variant]
                    for variant in ("processor", "output_formatter", "distribution")
                },
            },
            "savedPipelines": {"count": len(saved), "items": [_pipeline_brief(p) for p in saved]},
            "results": {
                "processedImages": len(backend._processed_metadata),
                "distributions": len(backend._distribution_metadata),
            },
            "queue": qm.get_stats(),
            "settings": {
                "hfTokenConfigured": settings.has_hf_token,
                "loadedModels": loaded_models,
                "maxUploadMB": backend.MAX_UPLOAD_BYTES // (1024 * 1024),
            },
            "security": {
                "loopbackOnly": True,
                "fileAccessRoots": roots.split(os.pathsep) if roots else "unrestricted-local",
            },
            "flow": [
                "overview() → list_steps()/get_step() o list_pipeline_examples()",
                "validate_pipeline(steps) → save_pipeline(name, steps)",
                "process_image(image_path, steps|pipeline_id, output_path) o process_batch(...)",
                "list_results()/get_result()/export_result() → delete_result(confirm=true)",
                "enqueue_images(...) + wait_for_jobs(jobIds) para trabajos en la cola de la UI",
            ],
        }

    # ------------------------------------------------------------ catálogo/pasos
    @mcp.tool()
    def list_steps(variant: str | None = None, query: str | None = None) -> dict[str, Any]:
        """Lista los pasos registrados (procesadores, salidas y distribuciones) con su JSON Schema."""
        backend = _backend()
        info_list = backend.get_registered_steps()
        if variant is not None:
            from step import StepVariant  # noqa: PLC0415
            allowed = {v.value for v in StepVariant}
            if variant not in allowed:
                raise ToolError(f"variant inválido: {variant!r}. Usa uno de: {sorted(allowed)}.")
            info_list = [s for s in info_list if s.variant.value == variant]
        if query:
            q = query.strip().lower()
            info_list = [
                s for s in info_list
                if q in s.id.lower() or q in s.name.lower() or q in s.description.lower()
            ]
        steps = []
        for info in info_list:
            data = info.model_dump(mode="json")
            data["configurable"] = bool(data.get("config_schema", {}).get("properties"))
            steps.append(data)
        return {"total": len(steps), "steps": steps}

    @mcp.tool()
    def get_step(step_id: str) -> dict[str, Any]:
        """Devuelve el esquema completo, configuración por defecto y ejemplo de un paso por step_id."""
        backend = _backend()
        info_list = backend.get_registered_steps()
        found = next((s for s in info_list if s.id == step_id), None)
        if found is None:
            raise ToolError(f"step_id desconocido: {step_id!r}. Usa list_steps().")
        default_config: dict[str, Any] = {}
        cls = backend._step_id_map.get(step_id)
        if cls is not None:
            try:
                default_config = cls().config_schema().model_dump(mode="json")
            except Exception as exc:
                default_config = {}
                # no bloquear la consulta del paso; se informa el error
                default_error = str(exc)
            else:
                default_error = None
        else:
            default_error = "Paso no instanciable"
        data = found.model_dump(mode="json")
        data["defaultConfig"] = default_config
        data["example"] = {"step_id": step_id, "config": default_config}
        if default_error:
            data["defaultConfigError"] = default_error
        return data

    @mcp.tool()
    def list_pipeline_examples() -> dict[str, Any]:
        """Recetas de pipelines listas para validar, guardar o ejecutar."""
        return pipeline_examples_payload()

    @mcp.tool()
    def validate_pipeline(steps: list[dict[str, Any]] | str) -> dict[str, Any]:
        """Valida orden, step_ids y configuración de un pipeline sin ejecutarlo."""
        compiled, error = _compile_pipeline(steps)
        if error or compiled is None:
            return {"valid": False, "error": error}
        pipeline, normalized = compiled
        return {
            "valid": True,
            "normalizedSteps": normalized,
            "summary": {
                "stepCount": pipeline.step_count,
                "processorCount": pipeline.processor_count,
                "formatter": pipeline.formatter.name if pipeline.formatter else None,
                "distributions": [s.name for s in pipeline.distribution_steps],
            },
        }

    # ---------------------------------------------------- biblioteca de pipelines
    @mcp.tool()
    def save_pipeline(
        name: str,
        steps: list[dict[str, Any]] | str,
        description: str = "",
        overwrite: bool = False,
    ) -> dict[str, Any]:
        """Crea (o actualiza con overwrite=true) un pipeline con nombre en la biblioteca del backend."""
        clean_name = (name or "").strip()
        if not clean_name:
            raise ToolError("El nombre del pipeline no puede estar vacío.")
        if len(clean_name) > 120:
            raise ToolError("El nombre del pipeline es demasiado largo (máx. 120 caracteres).")
        compiled, error = _compile_pipeline(steps)
        if error or compiled is None:
            raise ToolError(error or "Pipeline inválido.")
        normalized = compiled[1]
        with _pipeline_lock:
            store = _load_pipeline_store()
            now = _iso_now()
            existing = next(
                (p for p in store["pipelines"] if str(p.get("name", "")).strip().lower() == clean_name.lower()),
                None,
            )
            if existing is not None and not overwrite:
                raise ToolError(
                    f"Ya existe un pipeline llamado {clean_name!r} (id={existing.get('id')}); "
                    "usa overwrite=true para actualizarlo."
                )
            if existing is not None:
                record = existing
                record["name"] = clean_name
                record["description"] = description or ""
                record["steps"] = normalized
                record["updatedAt"] = now
            else:
                record = {
                    "id": uuid.uuid4().hex[:12],
                    "name": clean_name,
                    "description": description or "",
                    "steps": normalized,
                    "createdAt": now,
                    "updatedAt": now,
                }
                store["pipelines"].append(record)
            _write_pipeline_store(store)
        return {"saved": True, "created": existing is None, "pipeline": {**_pipeline_brief(record), "steps": record["steps"]}}

    @mcp.tool()
    def list_pipelines(query: str | None = None) -> dict[str, Any]:
        """Lista los pipelines guardados en la biblioteca MCP (resumen y pasos)."""
        store = _load_pipeline_store()
        records = [p for p in store["pipelines"] if isinstance(p, dict)]
        if query:
            q = query.strip().lower()
            records = [
                p for p in records
                if q in str(p.get("name", "")).lower()
                or q in str(p.get("description", "")).lower()
                or q in str(p.get("id", "")).lower()
            ]
        records = sorted(records, key=lambda p: str(p.get("updatedAt", "")), reverse=True)
        return {"total": len(records), "pipelines": [_pipeline_brief(p) for p in records]}

    @mcp.tool()
    def get_pipeline(pipeline_id: str) -> dict[str, Any]:
        """Devuelve un pipeline guardado por id o nombre exacto (incluye steps completos)."""
        record = _require_pipeline(pipeline_id)
        return {"pipeline": {**_pipeline_brief(record), "steps": record.get("steps", [])}}

    @mcp.tool()
    def delete_pipeline(pipeline_id: str, confirm: bool = False) -> dict[str, Any]:
        """Borra un pipeline guardado (exige confirm=true)."""
        if confirm is not True:
            raise ToolError("Operación destructiva: pasa confirm=true para borrar el pipeline.")
        with _pipeline_lock:
            store = _load_pipeline_store()
            record = None
            for rec in store["pipelines"]:
                if not isinstance(rec, dict):
                    continue
                key = str(pipeline_id).strip().lower()
                if str(rec.get("id", "")).lower() == key or str(rec.get("name", "")).lower() == key:
                    record = rec
                    break
            if record is None:
                raise ToolError(f"Pipeline guardado no encontrado: {pipeline_id!r}.")
            store["pipelines"] = [p for p in store["pipelines"] if p is not record]
            _write_pipeline_store(store)
        return {"deleted": True, "pipeline": _pipeline_brief(record)}

    # ------------------------------------------------------------- ejecución
    @mcp.tool()
    async def process_image(
        image_path: str,
        steps: list[dict[str, Any]] | str | None = None,
        pipeline_id: str | None = None,
        output_path: str | None = None,
        overwrite: bool = False,
    ) -> dict[str, Any]:
        """Procesa una imagen de forma síncrona (ruta local) y guarda el resultado en el backend.

        Usa steps (lista/JSON) o pipeline_id (guardado). Si indicas output_path, copia allí el
        archivo principal (imagen o ZIP de distribución); puede ser archivo o directorio.
        """
        backend = _backend()
        normalized = _resolve_steps(steps, pipeline_id)
        path, data, content_type = _read_image_file(image_path)
        upload = _make_upload(data, path.name, content_type)
        from fastapi import HTTPException  # noqa: PLC0415

        try:
            result = await backend.process_image_endpoint(
                image=upload,
                pipeline=json.dumps(normalized),
            )
        except HTTPException as exc:
            message = exc.detail if isinstance(exc.detail, str) else _json_dumps(exc.detail)
            raise ToolError(f"KromaFlow rechazó el procesamiento: {message}") from exc
        enriched = _enrich_sync_result(result)
        enriched["inputPath"] = str(path)
        enriched["pipelineSteps"] = len(normalized)
        if output_path:
            copied = _copy_result_to(enriched["resultId"], output_path, overwrite=overwrite)
            enriched["outputPath"] = copied["outputPath"]
        return enriched

    @mcp.tool()
    async def process_batch(
        image_paths: list[str] | None = None,
        input_dir: str | None = None,
        steps: list[dict[str, Any]] | str | None = None,
        pipeline_id: str | None = None,
        output_dir: str | None = None,
        overwrite: bool = False,
        recursive: bool = False,
        timeout_seconds: float = 300.0,
    ) -> dict[str, Any]:
        """Procesa un lote de imágenes (lista y/o carpeta) usando la cola compartida y espera el resultado."""
        normalized = _resolve_steps(steps, pipeline_id)
        paths = _collect_image_paths(image_paths, input_dir, recursive=recursive)
        enqueued, failed = await _enqueue_paths(paths, normalized, tolerate_errors=True)
        job_ids = [item["jobId"] for item in enqueued]
        waited = await _wait_job_ids(job_ids, timeout_seconds) if job_ids else {"done": True, "timedOut": False, "jobs": []}
        jobs = waited["jobs"]
        output_errors: list[dict[str, Any]] = []
        if output_dir and jobs:
            out_dir = _resolve_fs_path(output_dir, "write")
            out_dir.mkdir(parents=True, exist_ok=True)
            for job in jobs:
                if job.get("status") != "completed":
                    continue
                rid = job.get("resultId")
                if not isinstance(rid, str):
                    continue
                try:
                    source, meta = _result_source_path(rid)
                    name = job.get("resultName") or meta.get("displayName") or meta.get("originalName") or source.name
                    safe_name = _safe_filename(name, source.name)
                    target = out_dir / safe_name
                    if target.exists() and not overwrite:
                        raise ToolError(f"El destino ya existe: {target} (usa overwrite=true).")
                    if target.exists() and target.is_dir():
                        raise ToolError(f"El destino es un directorio: {target}")
                    shutil.copy2(source, target)
                    job["outputPath"] = str(target)
                except ToolError as exc:
                    output_errors.append({"jobId": job.get("jobId"), "error": str(exc)})
        completed = sum(1 for j in jobs if j.get("status") == "completed")
        failed_jobs = sum(1 for j in jobs if j.get("status") == "failed")
        pending = sum(1 for j in jobs if j.get("status") not in ("completed", "failed"))
        return {
            "totalRequested": len(paths),
            "enqueued": len(job_ids),
            "completed": completed,
            "failed": failed_jobs + len(failed),
            "pending": pending,
            "timedOut": waited["timedOut"],
            "jobs": jobs,
            "enqueueErrors": failed,
            "outputErrors": output_errors,
            "outputDir": str(output_dir) if output_dir else None,
        }

    # ------------------------------------------------------------- cola
    @mcp.tool()
    async def enqueue_images(
        image_paths: list[str] | None = None,
        input_dir: str | None = None,
        steps: list[dict[str, Any]] | str | None = None,
        pipeline_id: str | None = None,
        recursive: bool = False,
    ) -> dict[str, Any]:
        """Encola imágenes en la cola compartida del backend (visible en la UI); devuelve los jobIds."""
        normalized = _resolve_steps(steps, pipeline_id)
        paths = _collect_image_paths(image_paths, input_dir, recursive=recursive)
        enqueued, failed = await _enqueue_paths(paths, normalized, tolerate_errors=False)
        return {"count": len(enqueued), "jobs": enqueued, "failed": failed, "flow": "wait_for_jobs(jobIds)"}

    @mcp.tool()
    def get_queue_status(include_jobs: bool = True, limit: int = 50) -> dict[str, Any]:
        """Estado de la cola compartida y (opcionalmente) últimos trabajos."""
        backend = _backend()
        qm = backend._get_queue_manager()
        jobs = qm.get_all_jobs()
        total = len(jobs)
        selected = list(reversed(jobs[-max(1, min(limit, 200)):])) if include_jobs else []
        enriched = []
        for item in selected:
            view = dict(item)
            rid = view.get("resultId")
            if isinstance(rid, str):
                stored = _describe_result(rid)
                if stored:
                    view["result"] = stored
            enriched.append(view)
        return {"stats": qm.get_stats(), "totalJobs": total, "jobs": enriched}

    @mcp.tool()
    async def wait_for_jobs(job_ids: list[str], timeout_seconds: float = 120.0) -> dict[str, Any]:
        """Espera a que terminen los trabajos indicados (completed/failed) hasta el timeout."""
        return await _wait_job_ids(job_ids, timeout_seconds)

    # ------------------------------------------------------------- resultados
    @mcp.tool()
    def list_results(limit: int = 50, offset: int = 0, query: str | None = None) -> dict[str, Any]:
        """Lista imágenes procesadas y distribuciones guardadas en el backend."""
        backend = _backend()
        limit = max(1, min(int(limit), 200))
        offset = max(0, int(offset))

        def matches(item: dict[str, Any]) -> bool:
            if not query:
                return True
            q = query.strip().lower()
            return any(q in str(item.get(k, "")).lower() for k in ("id", "displayName", "originalName", "type"))

        processed = []
        for rid, meta in backend._processed_metadata.items():
            desc = _describe_result(rid)
            if desc and matches(desc):
                processed.append(desc)
        distributions = []
        for rid in backend._distribution_metadata:
            desc = _describe_result(rid)
            if desc and matches(desc):
                distributions.append(desc)
        processed.sort(key=lambda d: str(d.get("createdAt", "")), reverse=True)
        distributions.sort(key=lambda d: str(d.get("createdAt", "")), reverse=True)
        return {
            "totalProcessed": len(processed),
            "totalDistributions": len(distributions),
            "limit": limit,
            "offset": offset,
            "processed": processed[offset:offset + limit],
            "distributions": distributions[offset:offset + limit],
        }

    @mcp.tool()
    def get_result(result_id: str) -> dict[str, Any]:
        """Detalle y ruta en disco de un resultado procesado o distribución por su id."""
        desc = _describe_result(result_id)
        if desc is None:
            raise ToolError(f"Resultado no encontrado: {result_id!r}. Usa list_results().")
        return desc

    @mcp.tool()
    def export_result(result_id: str, output_path: str, overwrite: bool = False) -> dict[str, Any]:
        """Copia un resultado (imagen o ZIP) a output_path (archivo o directorio)."""
        return _copy_result_to(result_id, output_path, overwrite=overwrite)

    @mcp.tool()
    def delete_result(result_id: str, confirm: bool = False) -> dict[str, Any]:
        """Elimina un resultado procesado o distribución del almacenamiento (exige confirm=true)."""
        if confirm is not True:
            raise ToolError("Operación destructiva: pasa confirm=true para borrar el resultado.")
        backend = _backend()
        deleted = False
        kind = None
        if result_id in backend._processed_metadata:
            backend.delete_processed_image(result_id)
            deleted = True
            kind = "processed"
        if result_id in backend._distribution_metadata:
            meta = backend._distribution_metadata.pop(result_id, None)
            file_path = Path(backend.STORAGE_DIR) / f"{result_id}.zip"
            try:
                file_path.unlink(missing_ok=True)
            except OSError:
                pass
            backend._save_distribution_metadata(backend._distribution_metadata)
            deleted = True
            kind = "distribution" if not kind else "processed+distribution"
            if meta is not None:
                # si existía, queda constancia en la respuesta
                pass
        if not deleted:
            raise ToolError(f"Resultado no encontrado: {result_id!r}.")
        return {"deleted": True, "kind": kind, "resultId": result_id}

    # --------------------------------------------------------------- ajustes
    @mcp.tool()
    def get_settings() -> dict[str, Any]:
        """Ajustes efectivos (sin exponer el token de Hugging Face)."""
        backend = _backend()
        s = backend.Settings.get_instance()
        return {
            "hfTokenConfigured": s.has_hf_token,
            "maxUploadMB": backend.MAX_UPLOAD_BYTES // (1024 * 1024),
            "loadedModels": [m.value for m in backend.ModelManager.get_instance().loaded_models],
            "stepsCount": len(backend.get_registered_steps()),
        }

    @mcp.tool()
    def set_hf_token(token: str) -> dict[str, Any]:
        """Configura el token de Hugging Face en memoria (no se persiste ni se devuelve)."""
        if not isinstance(token, str) or not token.strip():
            raise ToolError("Token vacío; usa clear_hf_token() si quieres borrarlo.")
        backend = _backend()
        response = backend.set_hf_token({"token": token.strip()})
        return {"status": "ok", "hfTokenConfigured": bool(response.get("hfTokenConfigured"))}

    @mcp.tool()
    def clear_hf_token() -> dict[str, Any]:
        """Borra el token de Hugging Face de la memoria del backend."""
        backend = _backend()
        response = backend.clear_hf_token()
        return {"status": "ok", "hfTokenConfigured": bool(response.get("hfTokenConfigured"))}

    @mcp.tool()
    def unload_idle_models() -> dict[str, Any]:
        """Descarga de memoria los modelos de IA inactivos (los recarga al usarse de nuevo)."""
        backend = _backend()
        mgr = backend.ModelManager.get_instance()
        unloaded = mgr.unload_idle_models()
        return {"unloaded": unloaded, "loadedModels": [m.value for m in mgr.loaded_models]}

    # ------------------------------------------------------------- recursos
    @mcp.resource("kromaflow://guide")
    def resource_guide() -> str:
        """Guía operativa de KromaFlow MCP (reglas, ejemplos, límites y seguridad)."""
        return _guide_markdown()

    @mcp.resource("kromaflow://steps")
    def resource_steps() -> str:
        """Catálogo de pasos registrados (JSON)."""
        return _json_dumps(list_steps())

    @mcp.resource("kromaflow://pipelines")
    def resource_pipelines() -> str:
        """Biblioteca de pipelines guardados (JSON)."""
        return _json_dumps(list_pipelines())

    @mcp.resource("kromaflow://results")
    def resource_results() -> str:
        """Resultados procesados y distribuciones (JSON)."""
        return _json_dumps(list_results(limit=200))

    @mcp.resource("kromaflow://queue")
    def resource_queue() -> str:
        """Estado de la cola compartida (JSON)."""
        return _json_dumps(get_queue_status(include_jobs=True, limit=200))

    @mcp.resource("kromaflow://settings")
    def resource_settings() -> str:
        """Ajustes efectivos sin secretos (JSON)."""
        return _json_dumps(get_settings())

    return mcp


mcp = build_server()
