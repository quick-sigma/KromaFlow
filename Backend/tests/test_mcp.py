"""Pruebas de la capa MCP de KromaFlow.

Cubre las herramientas FastMCP directamente y una prueba de integración
real sobre Streamable HTTP (/mcp) con uvicorn + cliente MCP.
"""
from __future__ import annotations

import asyncio
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

pytest.importorskip("mcp")

import main  # noqa: E402
import mcp_layer  # noqa: E402
from mcp.server.fastmcp.exceptions import ToolError  # noqa: E402
from settings import Settings  # noqa: E402

BACKEND = Path(__file__).resolve().parent.parent


# ── Helpers ──────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def _isolate_storage(monkeypatch, tmp_path):
    """Aísla almacenamiento, metadatos y settings para cada test directo."""
    storage_dir = tmp_path / "processed"
    storage_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(main, "STORAGE_DIR", storage_dir)
    monkeypatch.setattr(main, "_METADATA_FILE", storage_dir / "metadata.json")
    monkeypatch.setattr(main, "_DISTRIBUTION_METADATA_FILE", storage_dir / "distribution_metadata.json")
    main._processed_metadata.clear()
    main._distribution_metadata.clear()
    Settings.get_instance().hf_token = None
    yield
    main._processed_metadata.clear()
    main._distribution_metadata.clear()
    Settings.get_instance().hf_token = None


def _make_image(path: Path, size=(320, 200), color=(200, 40, 60), fmt="PNG") -> Path:
    im = Image.new("RGB", size, color=color)
    for x in range(20, 120):
        for y in range(30, 120):
            im.putpixel((x, y), (240, 240, 240))
    im.save(path, format=fmt)
    return path


async def _call(name: str, args: dict | None = None):
    result = await mcp_layer.mcp.call_tool(name, args or {})
    content, structured = result if isinstance(result, tuple) else (result, None)
    if structured is not None:
        return structured
    text = content[0].text if content else ""
    return json.loads(text)


def call(name: str, args: dict | None = None):
    return asyncio.run(_call(name, args))


def _web_avif() -> list[dict]:
    return [
        {"step_id": "resize", "config": {"preset": "1280x720", "mode": "fit"}},
        {"step_id": "avif_fmt", "config": {"quality": 80}},
    ]


def _srcset() -> list[dict]:
    return [
        {"step_id": "resize", "config": {"preset": "1280x720", "mode": "fit"}},
        {"step_id": "png_fmt", "config": {"quality": 6}},
        {"step_id": "srcset_dist", "config": {"sizes": [160, 320]}},
    ]


# ── Catálogo y validación ────────────────────────────────────────────────────


class TestCatalogAndValidation:
    def test_overview_and_registered_tools(self):
        assert len(mcp_layer.mcp._tool_manager.list_tools()) == 22
        ov = call("overview")
        assert ov["sistema"] == "KromaFlow"
        assert ov["mcpUrl"] == "http://127.0.0.1:55558/mcp"
        assert ov["steps"]["count"] == 11
        assert "resize" in ov["steps"]["ids"]
        assert ov["security"]["loopbackOnly"] is True

    def test_list_steps_filters(self):
        all_steps = call("list_steps")
        assert all_steps["total"] == 11
        procs = call("list_steps", {"variant": "processor"})
        assert procs["total"] == 5
        assert all(s["variant"] == "processor" for s in procs["steps"])
        found = call("list_steps", {"query": "avif"})
        assert any(s["id"] == "avif_fmt" for s in found["steps"])
        with pytest.raises(ToolError):
            call("list_steps", {"variant": "inventado"})

    def test_get_step_schema_defaults_and_unknown(self):
        step = call("get_step", {"step_id": "resize"})
        assert step["defaultConfig"]["preset"] == "1920x1080"
        assert step["config_schema"]["properties"]["mode"]
        assert step["example"]["step_id"] == "resize"
        with pytest.raises(ToolError):
            call("get_step", {"step_id": "no_existe"})

    def test_examples_are_valid(self):
        examples = call("list_pipeline_examples")
        assert examples["total"] >= 5
        assert all(ex["valid"] for ex in examples["examples"].values())

    def test_validate_pipeline_ok_and_errors(self):
        ok = call("validate_pipeline", {"steps": _web_avif()})
        assert ok["valid"] is True
        assert ok["normalizedSteps"][0]["config"]["preset"] == "1280x720"
        assert ok["summary"]["formatter"] == "AVIF Image Output"

        bad_order = call("validate_pipeline", {"steps": [
            {"step_id": "avif_fmt", "config": {}},
            {"step_id": "resize", "config": {}},
        ]})
        assert bad_order["valid"] is False
        assert "inválido" in bad_order["error"].lower()

        bad_config = call("validate_pipeline", {"steps": [
            {"step_id": "resize", "config": {"preset": "no-existe"}},
            {"step_id": "avif_fmt", "config": {}},
        ]})
        assert bad_config["valid"] is False

        empty = call("validate_pipeline", {"steps": []})
        assert empty["valid"] is False

        bad_json = call("validate_pipeline", {"steps": "{no es json"})
        assert bad_json["valid"] is False


# ── Biblioteca de pipelines ──────────────────────────────────────────────────


class TestPipelineLibrary:
    def test_save_list_get_overwrite_delete(self):
        saved = call("save_pipeline", {
            "name": "Web AVIF",
            "steps": _web_avif(),
            "description": "Pipeline de prueba",
        })
        assert saved["saved"] is True and saved["created"] is True
        pid = saved["pipeline"]["id"]
        assert saved["pipeline"]["stepCount"] == 2

        listed = call("list_pipelines")
        assert listed["total"] == 1 and listed["pipelines"][0]["name"] == "Web AVIF"

        got = call("get_pipeline", {"pipeline_id": "web avif"})  # por nombre, case-insensitive
        assert got["pipeline"]["id"] == pid
        assert got["pipeline"]["steps"] == saved["pipeline"]["steps"]

        with pytest.raises(ToolError):
            call("save_pipeline", {"name": "Web AVIF", "steps": _web_avif()})

        updated = call("save_pipeline", {
            "name": "Web AVIF",
            "steps": _srcset(),
            "description": "Actualizado",
            "overwrite": True,
        })
        assert updated["created"] is False
        assert updated["pipeline"]["id"] == pid
        assert updated["pipeline"]["stepCount"] == 3
        assert (Path(main.STORAGE_DIR).parent / "pipelines.json").is_file()

        with pytest.raises(ToolError):
            call("delete_pipeline", {"pipeline_id": pid})
        deleted = call("delete_pipeline", {"pipeline_id": pid, "confirm": True})
        assert deleted["deleted"] is True
        assert call("list_pipelines")["total"] == 0
        with pytest.raises(ToolError):
            call("get_pipeline", {"pipeline_id": pid})


# ── Procesamiento, resultados y seguridad ───────────────────────────────────


class TestProcessingAndResults:
    def test_process_image_with_saved_pipeline_and_export(self, tmp_path):
        image = _make_image(tmp_path / "foto.png")
        saved = call("save_pipeline", {"name": "Avatar AVIF", "steps": _web_avif()})
        out = tmp_path / "salida.avif"
        res = call("process_image", {
            "image_path": str(image),
            "pipeline_id": saved["pipeline"]["id"],
            "output_path": str(out),
        })
        assert res["type"] == "image/avif"
        assert res["stored"]["exists"] is True
        assert res["dimensions"]["height"] == 720
        assert out.is_file() and out.stat().st_size == res["size"]
        result_id = res["resultId"]

        got = call("get_result", {"result_id": result_id})
        assert got["kind"] == "processed" and got["exists"] is True
        listed = call("list_results")
        assert listed["totalProcessed"] == 1

        exp = call("export_result", {
            "result_id": result_id,
            "output_path": str(tmp_path / "export"),
            "overwrite": True,
        })
        assert Path(exp["outputPath"]).is_file()
        with pytest.raises(ToolError):
            call("export_result", {"result_id": result_id, "output_path": str(tmp_path / "salida.avif")})

        with pytest.raises(ToolError):
            call("delete_result", {"result_id": result_id})
        deleted = call("delete_result", {"result_id": result_id, "confirm": True})
        assert deleted["deleted"] is True
        assert not Path(got["storedPath"]).exists()
        assert call("list_results")["totalProcessed"] == 0

    def test_process_distribution_and_output_dir(self, tmp_path):
        image = _make_image(tmp_path / "src.png", size=(800, 600))
        out_dir = tmp_path / "out"
        out_dir.mkdir()
        res = call("process_image", {
            "image_path": str(image),
            "steps": _srcset(),
            "output_path": str(out_dir),
        })
        assert res["type"] == "application/zip"
        assert res["name"].endswith(".zip")
        assert "srcset_dist" in res["distributions"]
        assert res["stored"]["exists"] is True
        assert res["primaryImageStored"]["exists"] is True
        assert Path(res["outputPath"]).is_file()
        dist_id = res["resultId"]
        dist = call("get_result", {"result_id": dist_id})
        assert dist["kind"] == "distribution"
        listed = call("list_results")
        assert listed["totalDistributions"] == 1
        assert listed["totalProcessed"] >= 1
        assert call("delete_result", {"result_id": dist_id, "confirm": True})["deleted"] is True

    def test_process_image_accepts_json_steps_string(self, tmp_path):
        image = _make_image(tmp_path / "json.png")
        res = call("process_image", {"image_path": str(image), "steps": json.dumps(_web_avif())})
        assert res["type"] == "image/avif"
        assert res["stored"]["exists"] is True

    def test_process_image_errors(self, tmp_path):
        with pytest.raises(ToolError):
            call("process_image", {"image_path": str(tmp_path / "no.png"), "steps": _web_avif()})
        with pytest.raises(ToolError):
            call("process_image", {"image_path": str(_make_image(tmp_path / "x.png"))})
        bad = tmp_path / "bad.png"
        bad.write_bytes(b"esto no es una imagen")
        with pytest.raises(ToolError):
            call("process_image", {"image_path": str(bad), "steps": _web_avif()})

    def test_mcp_roots_restriction(self, tmp_path, monkeypatch):
        allowed_dir = tmp_path / "allowed"
        allowed_dir.mkdir()
        outside = _make_image(tmp_path / "outside.png")
        inside = _make_image(allowed_dir / "inside.png")
        monkeypatch.setenv("KROMAFLOW_MCP_ROOTS", str(allowed_dir))
        with pytest.raises(ToolError):
            call("process_image", {"image_path": str(outside), "steps": _web_avif()})
        res = call("process_image", {"image_path": str(inside), "steps": _web_avif()})
        assert res["stored"]["exists"] is True
        with pytest.raises(ToolError):
            call("export_result", {
                "result_id": res["resultId"],
                "output_path": str(tmp_path / "fuera.avif"),
            })

    def test_settings_tokens_and_models(self):
        assert call("get_settings")["hfTokenConfigured"] is False
        configured = call("set_hf_token", {"token": "hf_dummy_para_test"})
        assert configured["hfTokenConfigured"] is True
        assert "token" not in configured
        got = call("get_settings")
        assert got["hfTokenConfigured"] is True
        cleared = call("clear_hf_token")
        assert cleared["hfTokenConfigured"] is False
        with pytest.raises(ToolError):
            call("set_hf_token", {"token": "   "})
        unloaded = call("unload_idle_models")
        assert unloaded["unloaded"] >= 0
        assert isinstance(unloaded["loadedModels"], list)


# ── Integración real por Streamable HTTP (/mcp) con cola ────────────────────


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def test_mcp_streamable_http_end_to_end(tmp_path):
    from mcp import ClientSession
    from mcp.client.streamable_http import streamablehttp_client

    port = _free_port()
    storage = tmp_path / "storage" / "processed"
    env = dict(os.environ)
    env.update({
        "KROMAFLOW_STORAGE_DIR": str(storage),
        "PYTHONUNBUFFERED": "1",
    })
    log_path = tmp_path / "uvicorn.log"
    log_file = log_path.open("wb")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(BACKEND),
        env=env,
        stdout=log_file,
        stderr=subprocess.STDOUT,
    )
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                raise AssertionError("uvicorn terminó antes de arrancar:\n" + log_path.read_text(errors="replace"))
            try:
                with urllib.request.urlopen(f"{base}/api/steps", timeout=1) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.25)
        else:
            raise AssertionError("uvicorn no respondió a tiempo:\n" + log_path.read_text(errors="replace"))

        # la UI y la API siguen funcionando con el montaje MCP
        with urllib.request.urlopen(f"{base}/api/steps", timeout=3) as resp:
            assert len(json.loads(resp.read())) == 11
        assert urllib.request.urlopen(f"{base}/docs", timeout=3).status == 200

        image_a = _make_image(tmp_path / "a.png")
        image_b = _make_image(tmp_path / "b.png", color=(20, 80, 220))
        out_dir = tmp_path / "batch-out"

        async def scenario():
            url = f"{base}/mcp"
            async with streamablehttp_client(url) as (read, write, _):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    assert init.serverInfo.name == "kromaflow"

                    async def sc(name, args=None):
                        result = await session.call_tool(name, args or {})
                        assert not result.isError, result.content[0].text if result.content else "tool error"
                        text = result.content[0].text if result.content else ""
                        try:
                            return json.loads(text)
                        except json.JSONDecodeError:
                            return text

                    tools = {t.name for t in (await session.list_tools()).tools}
                    assert {"overview", "process_image", "process_batch", "enqueue_images", "wait_for_jobs"} <= tools
                    resources = {str(r.uri) for r in (await session.list_resources()).resources}
                    assert "kromaflow://guide" in resources and "kromaflow://steps" in resources
                    guide = (await session.read_resource("kromaflow://guide")).contents[0].text
                    assert "KromaFlow MCP" in guide

                    ov = await sc("overview", {})
                    assert ov["steps"]["count"] == 11

                    saved = await sc("save_pipeline", {"name": "HTTP Pipeline", "steps": _web_avif()})
                    assert saved["saved"] is True
                    saved_id = saved["pipeline"]["id"]

                    # process_batch usa la cola compartida y escribe en output_dir
                    batch = await sc("process_batch", {
                        "image_paths": [str(image_a), str(image_b)],
                        "pipeline_id": saved_id,
                        "output_dir": str(out_dir),
                        "overwrite": True,
                        "timeout_seconds": 60,
                    })
                    assert batch["totalRequested"] == 2
                    assert batch["completed"] == 2 and batch["failed"] == 0
                    assert len(list(out_dir.glob("*.avif"))) == 2

                    enq = await sc("enqueue_images", {
                        "image_paths": [str(image_a)],
                        "steps": _web_avif(),
                    })
                    assert enq["count"] == 1
                    waited = await sc("wait_for_jobs", {"job_ids": [enq["jobs"][0]["jobId"]], "timeout_seconds": 30})
                    assert waited["done"] is True
                    assert waited["jobs"][0]["status"] == "completed"
                    assert waited["jobs"][0]["result"]["exists"] is True

                    queue = await sc("get_queue_status", {"include_jobs": False})
                    assert queue["stats"]["totalCompleted"] >= 3

                    results = await sc("list_results", {})
                    assert results["totalProcessed"] >= 3

                    # error esperado por confirmación ausente
                    bad_delete = await session.call_tool("delete_result", {"result_id": waited["jobs"][0]["resultId"]})
                    assert bad_delete.isError
                    assert (await session.read_resource("kromaflow://steps")).contents[0].text

        asyncio.run(scenario())
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)
        log_file.close()
