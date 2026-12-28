"""Processing queue manager — processes one image at a time with WebSocket status updates.

Features
--------
* Async queue ensures images are processed sequentially (one at a time).
* Each job transitions through states: enqueued → processing → completed / failed.
* WebSocket broadcasting keeps all connected clients in sync.
* Progress reporting (0–100 %) for per-image and overall queue progress.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

from fastapi import WebSocket

from image_io import open_image_auto_oriented

logger = logging.getLogger(__name__)

# ── Content-type to file extension mapping (mirrors main.py) ──────────────────

_CONTENT_TYPE_EXT: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/avif": ".avif",
    "image/gif": ".gif",
    "image/bmp": ".bmp",
    "image/tiff": ".tiff",
    "application/zip": ".zip",
}


def _ext_from_content_type(content_type: str) -> str:
    return _CONTENT_TYPE_EXT.get(content_type, ".bin")


# ── Job status enum ──────────────────────────────────────────────────────────


class JobStatus(str, Enum):
    """States a processing job transitions through."""

    ENQUEUED = "enqueued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


# ── Job model ────────────────────────────────────────────────────────────────


class ProcessingJob:
    """A single image-processing job."""

    def __init__(
        self,
        job_id: str,
        image_data: bytes,
        original_name: str,
        pipeline: list[dict],
        content_type: str,
    ) -> None:
        self.job_id = job_id
        self.image_data = image_data
        self.original_name = original_name
        self.pipeline = pipeline
        self.content_type = content_type
        self.status = JobStatus.ENQUEUED
        self.progress = 0  # 0–100
        self.error: str | None = None
        self.result_id: str | None = None
        self.result_name: str | None = None
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.completed_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialise job state for WebSocket messages."""
        return {
            "jobId": self.job_id,
            "originalName": self.original_name,
            "status": self.status.value,
            "progress": self.progress,
            "error": self.error,
            "resultId": self.result_id,
            "resultName": self.result_name,
            "createdAt": self.created_at,
            "completedAt": self.completed_at,
        }


# ── Queue stats ──────────────────────────────────────────────────────────────


class QueueStats:
    """Overall queue statistics broadcast to clients."""

    def __init__(self) -> None:
        self.total_enqueued = 0
        self.total_completed = 0
        self.total_failed = 0
        self.pending_count = 0
        self.current_job: ProcessingJob | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "totalEnqueued": self.total_enqueued,
            "totalCompleted": self.total_completed,
            "totalFailed": self.total_failed,
            "totalProcessed": self.total_completed + self.total_failed,
            "pendingCount": self.pending_count,
            "currentJobId": self.current_job.job_id if self.current_job else None,
        }


# ── Queue manager ────────────────────────────────────────────────────────────


class QueueManager:
    """Manages image processing jobs, background processing, and WebSocket broadcasts.

    This is a singleton per application — use ``QueueManager.get_instance()``.
    """

    _instance: QueueManager | None = None

    @classmethod
    def get_instance(cls) -> QueueManager:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self) -> None:
        self._queue: asyncio.Queue[ProcessingJob] = asyncio.Queue()
        self._jobs: dict[str, ProcessingJob] = {}
        self._stats = QueueStats()
        self._websockets: list[WebSocket] = []
        self._processing_task: asyncio.Task[None] | None = None
        self._running = False

        # Callbacks for external result persistence
        self._result_callback = self._default_result_callback

    def set_result_callback(self, callback: Any) -> None:
        """Set a callback invoked when a job completes successfully.

        The callback receives ``(job, image_bytes, content_type)`` and should
        return ``(result_id, result_name)`` or raise on failure.
        """
        self._result_callback = callback

    async def _default_result_callback(
        self, job: ProcessingJob, image_bytes: bytes, content_type: str
    ) -> tuple[str, str]:
        """Placeholder — replaced by :meth:`set_result_callback` at app startup."""
        msg = (
            "QueueManager result callback not configured. "
            "Call set_result_callback() before processing jobs."
        )
        raise RuntimeError(msg)

    # ── WebSocket management ──────────────────────────────────────────────

    async def connect(self, websocket: WebSocket) -> None:
        """Accept a new WebSocket connection and send current state."""
        await websocket.accept()
        self._websockets.append(websocket)

        # Send full state sync
        await websocket.send_json({
            "type": "state_sync",
            "jobs": [job.to_dict() for job in self._jobs.values()],
            "stats": self._stats.to_dict(),
        })

    async def disconnect(self, websocket: WebSocket) -> None:
        """Remove a disconnected WebSocket."""
        if websocket in self._websockets:
            self._websockets.remove(websocket)

    async def _broadcast(self, message: dict[str, Any]) -> None:
        """Send a JSON message to all connected WebSocket clients."""
        dead: list[WebSocket] = []
        for ws in self._websockets:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            await self.disconnect(ws)

    # ── Job management ────────────────────────────────────────────────────

    async def enqueue(
        self,
        image_data: bytes,
        original_name: str,
        pipeline: list[dict],
        content_type: str,
    ) -> str:
        """Add a processing job to the queue and return its job ID.

        Starts the background processing loop if it is not already running.
        """
        job_id = str(uuid.uuid4())
        job = ProcessingJob(
            job_id=job_id,
            image_data=image_data,
            original_name=original_name,
            pipeline=pipeline,
            content_type=content_type,
        )

        self._jobs[job_id] = job
        self._stats.total_enqueued += 1

        await self._queue.put(job)
        self._stats.pending_count = self._pending_count()

        # Notify clients
        await self._broadcast({
            "type": "job_enqueued",
            "job": job.to_dict(),
            "stats": self._stats.to_dict(),
        })

        # Start background processing if not running
        if not self._running:
            self._running = True
            self._processing_task = asyncio.create_task(self._process_loop())

        return job_id

    def get_job(self, job_id: str) -> ProcessingJob | None:
        """Look up a job by its ID."""
        return self._jobs.get(job_id)

    def _pending_count(self) -> int:
        """Number of jobs still waiting to be processed (excludes cancelled)."""
        return sum(1 for job in self._jobs.values() if job.status == JobStatus.ENQUEUED)

    async def cancel_job(self, job_id: str) -> ProcessingJob:
        """Cancel an enqueued job and release its image bytes."""
        job = self._jobs.get(job_id)
        if job is None:
            raise KeyError(job_id)
        if job.status != JobStatus.ENQUEUED:
            raise ValueError(f"No se puede cancelar un trabajo en estado '{job.status.value}'")
        job.status = JobStatus.CANCELLED
        job.error = "Cancelado por el usuario"
        job.completed_at = datetime.now(timezone.utc).isoformat()
        job.image_data = b""
        self._stats.pending_count = self._pending_count()
        await self._broadcast({
            "type": "job_cancelled",
            "job": job.to_dict(),
            "stats": self._stats.to_dict(),
        })
        return job

    async def clear_finished(self) -> int:
        """Remove completed, failed and cancelled jobs from the queue history."""
        finished = [
            job_id for job_id, job in self._jobs.items()
            if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED)
        ]
        for job_id in finished:
            self._jobs[job_id].image_data = b""
            del self._jobs[job_id]
        self._stats.pending_count = self._pending_count()
        await self._broadcast({
            "type": "queue_cleared",
            "removed": len(finished),
            "stats": self._stats.to_dict(),
        })
        return len(finished)

    # ── Background processing ─────────────────────────────────────────────

    async def _process_loop(self) -> None:
        """Background task: process jobs from the queue one at a time."""
        try:
            while self._running:
                try:
                    job = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    if self._queue.empty():
                        self._running = False
                        break
                    continue

                if job.status == JobStatus.CANCELLED:
                    self._stats.pending_count = self._pending_count()
                    continue
                await self._process_job(job)
                job.image_data = b""

                if self._queue.empty():
                    self._running = False
                    break
        except Exception as exc:
            logger.exception("Processing loop crashed: %s", exc)
            self._running = False

    async def _process_job(self, job: ProcessingJob) -> None:
        """Process a single job — update state, execute pipeline, broadcast."""
        # ── Mark as processing ────────────────────────────────────────────
        job.status = JobStatus.PROCESSING
        job.progress = 0
        self._stats.current_job = job
        self._stats.pending_count = self._pending_count()

        await self._broadcast({
            "type": "job_processing",
            "job": job.to_dict(),
            "stats": self._stats.to_dict(),
        })

        try:
            # ── Simulate progress while setting up ────────────────────────
            job.progress = 5
            await self._broadcast_job_update(job)

            # Import here to avoid circular imports at module level
            import json as json_mod
            from step import Pipeline, _step_id_map

            # ── Parse pipeline ────────────────────────────────────────────
            steps_data = [s for s in job.pipeline if isinstance(s, dict) and "step_id" in s]
            if not steps_data:
                raise ValueError("Pipeline must contain at least one step")

            # ── Build steps ───────────────────────────────────────────────
            from step import Step as StepType

            steps: list[StepType] = []
            configs: dict[str, object] = {}

            for item in steps_data:
                step_id = item["step_id"]
                step_cls = _step_id_map.get(step_id)
                if step_cls is None:
                    raise ValueError(f"Unknown step ID {step_id!r}")

                raw_config = item.get("config", {})
                if not isinstance(raw_config, dict):
                    raise ValueError(
                        f"Config for step {step_id!r} must be a JSON object"
                    )

                step_instance = step_cls()
                steps.append(step_instance)

                validated_config = step_instance.config_schema(**raw_config)

                # Support repeatable steps: when the same step_id appears
                # multiple times, store all configs in a list consumed in
                # order by each step instance in Pipeline.execute().
                if step_id in configs:
                    existing = configs[step_id]
                    if isinstance(existing, list):
                        existing.append(validated_config)
                    else:
                        configs[step_id] = [existing, validated_config]
                else:
                    configs[step_id] = validated_config

            job.progress = 15
            await self._broadcast_job_update(job)

            # ── Validate pipeline ─────────────────────────────────────────
            pl = Pipeline(steps)

            job.progress = 20
            await self._broadcast_job_update(job)

            # ── Open image ────────────────────────────────────────────────
            pil_image = open_image_auto_oriented(job.image_data)
            job.image_data = b""

            job.progress = 25
            await self._broadcast_job_update(job)

            # ── Execute pipeline in thread pool to avoid blocking ─────────
            loop = asyncio.get_event_loop()

            def execute():
                return pl.execute(pil_image, configs)

            pipeline_result = await loop.run_in_executor(None, execute)
            data, content_type = pipeline_result

            job.progress = 80
            await self._broadcast_job_update(job)

            # ── Determine primary result ──────────────────────────────────
            # When distribution artifacts exist, the zip becomes the primary
            # download so the user gets the full set, not just the single image.
            distributions: dict[str, Any] = {}
            original_name = job.original_name or "image"

            primary_image_url: str | None = None
            result_content_type: str = content_type
            result_size: int = len(data)

            if pipeline_result.distributions:
                # Use the first distribution zip as the primary result
                first_dist = next(iter(pipeline_result.distributions.values()))
                zip_bytes = first_dist.get("zip_bytes")
                if zip_bytes:
                    result_id, display_name = await self._result_callback(
                        job, zip_bytes, "application/zip"
                    )
                    result_content_type = "application/zip"
                    result_size = len(zip_bytes)
                    # Override display name to be more descriptive
                    stem = Path(original_name).stem
                    suffix = first_dist.get("output_suffix", "dist")
                    display_name = f"{stem}-{suffix}.zip"

                    # ── Also store the primary image for thumbnail display ──
                    # Use the same callback so both the file on disk and the
                    # in-memory metadata in main.py are kept in sync.
                    img_id, _ = await self._result_callback(
                        job, data, content_type
                    )
                    primary_image_url = f"/api/images/{img_id}/download"

                    # Enrich with distribution metadata
                    distributions[first_dist.get("type", "distribution")] = {
                        "type": first_dist.get("type", "unknown"),
                        "format": first_dist.get("format", "png"),
                        "totalImages": first_dist.get("total_images", 0),
                        "zipSizeBytes": first_dist.get("zip_size_bytes", len(zip_bytes)),
                        "htmlSrcset": first_dist.get("html_srcset", ""),
                        "htmlPicture": first_dist.get("html_picture", ""),
                        "outputSuffix": first_dist.get("output_suffix", "dist"),
                        "primaryImageUrl": primary_image_url,
                    }
                else:
                    result_id, display_name = await self._result_callback(
                        job, data, content_type
                    )
            else:
                result_id, display_name = await self._result_callback(
                    job, data, content_type
                )

            job.result_id = result_id
            job.result_name = display_name
            job.status = JobStatus.COMPLETED
            job.progress = 100
            job.completed_at = datetime.now(timezone.utc).isoformat()
            self._stats.total_completed += 1
            self._stats.current_job = None

            # Enrich job dict with distribution info for WebSocket broadcast
            job_dict = job.to_dict()
            job_dict["resultType"] = result_content_type
            job_dict["resultSize"] = result_size
            if distributions:
                job_dict["distributions"] = distributions
            if primary_image_url:
                job_dict["primaryImageUrl"] = primary_image_url

            await self._broadcast({
                "type": "job_completed",
                "job": job_dict,
                "stats": self._stats.to_dict(),
            })

        except Exception as exc:
            logger.exception("Job %s failed: %s", job.job_id, exc)
            job.image_data = b""
            job.status = JobStatus.FAILED
            job.error = str(exc)
            job.completed_at = datetime.now(timezone.utc).isoformat()
            self._stats.total_failed += 1
            self._stats.current_job = None

            await self._broadcast({
                "type": "job_failed",
                "job": job.to_dict(),
                "stats": self._stats.to_dict(),
            })

    async def _broadcast_job_update(self, job: ProcessingJob) -> None:
        """Broadcast a generic job update with current stats."""
        await self._broadcast({
            "type": "job_update",
            "job": job.to_dict(),
            "stats": self._stats.to_dict(),
        })

    # ── Query ─────────────────────────────────────────────────────────────

    def get_all_jobs(self) -> list[dict[str, Any]]:
        return [job.to_dict() for job in self._jobs.values()]

    def get_stats(self) -> dict[str, Any]:
        return self._stats.to_dict()
