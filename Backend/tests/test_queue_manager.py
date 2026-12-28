# -*- coding: utf-8 -*-
"""Tests for the controllable processing queue (v0.5.2)."""
import asyncio

import pytest
from fastapi.testclient import TestClient

import main as main_mod
from main import app
from queue_manager import JobStatus, ProcessingJob, QueueManager


def _job(job_id: str, status: JobStatus = JobStatus.ENQUEUED, data: bytes = b"img") -> ProcessingJob:
    job = ProcessingJob(
        job_id=job_id,
        image_data=data,
        original_name="foto.png",
        pipeline=[{"step_id": "wm_remover", "config": {}}],
        content_type="image/png",
    )
    job.status = status
    return job


def test_cancel_and_clear_finished_release_image_data():
    async def scenario():
        qm = QueueManager()
        messages = []

        async def fake_broadcast(msg):
            messages.append(msg)

        async def idle_loop():
            await asyncio.sleep(3600)

        qm._broadcast = fake_broadcast
        qm._process_loop = idle_loop

        job_id = await qm.enqueue(
            b"raw-bytes", "foto.png", [{"step_id": "wm_remover", "config": {}}], "image/png"
        )
        assert qm.get_stats()["pendingCount"] == 1
        assert qm.get_job(job_id).image_data == b"raw-bytes"

        job = await qm.cancel_job(job_id)
        assert job.status == JobStatus.CANCELLED
        assert job.image_data == b""
        assert qm.get_stats()["pendingCount"] == 0
        assert any(m["type"] == "job_cancelled" and m["job"]["status"] == "cancelled" for m in messages)

        waiting = _job("waiting")
        qm._jobs["waiting"] = waiting
        qm._jobs["done"] = _job("done", JobStatus.COMPLETED, b"result")
        qm._jobs["bad"] = _job("bad", JobStatus.FAILED, b"bad")

        removed = await qm.clear_finished()
        assert removed == 3
        assert qm.get_job(job_id) is None
        assert qm.get_job("done") is None and qm.get_job("bad") is None
        assert qm.get_job("waiting") is waiting and waiting.image_data == b"img"
        cleared = [m for m in messages if m["type"] == "queue_cleared"][-1]
        assert cleared["removed"] == 3

        if qm._processing_task:
            qm._processing_task.cancel()
            try:
                await qm._processing_task
            except asyncio.CancelledError:
                pass

    asyncio.run(scenario())


def test_cancel_rejects_missing_or_non_enqueued_jobs():
    async def scenario():
        qm = QueueManager()
        with pytest.raises(KeyError):
            await qm.cancel_job("missing")
        qm._jobs["proc"] = _job("proc", JobStatus.PROCESSING)
        with pytest.raises(ValueError):
            await qm.cancel_job("proc")
        qm._jobs["done"] = _job("done", JobStatus.COMPLETED)
        with pytest.raises(ValueError):
            await qm.cancel_job("done")

    asyncio.run(scenario())


def test_failed_job_releases_image_data():
    async def scenario():
        qm = QueueManager()
        messages = []

        async def fake_broadcast(msg):
            messages.append(msg)

        qm._broadcast = fake_broadcast
        job = ProcessingJob("bad", b"payload", "foto.png", [], "image/png")
        await qm._process_job(job)
        assert job.status == JobStatus.FAILED
        assert job.image_data == b""
        assert job.error
        assert any(m["type"] == "job_failed" for m in messages)

    asyncio.run(scenario())


def test_queue_endpoints_cancel_and_clear(monkeypatch):
    qm = QueueManager()
    monkeypatch.setattr(main_mod, "_qm", qm)
    client = TestClient(app)

    assert client.delete("/api/queue/jobs/no-existe").status_code == 404

    waiting = _job("wait1")
    qm._jobs["wait1"] = waiting
    response = client.delete("/api/queue/jobs/wait1")
    assert response.status_code == 200
    body = response.json()
    assert body["cancelled"] is True
    assert body["job"]["status"] == "cancelled"
    assert waiting.image_data == b""
    assert client.delete("/api/queue/jobs/wait1").status_code == 409

    qm._jobs["done1"] = _job("done1", JobStatus.COMPLETED, b"zz")
    response = client.post("/api/queue/clear")
    assert response.status_code == 200
    assert response.json()["cleared"] == 2
    assert qm.get_job("done1") is None