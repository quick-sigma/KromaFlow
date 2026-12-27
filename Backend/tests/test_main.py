"""Integration tests for the FastAPI application."""

import json
import pytest
from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


# ── Fixture: isolate storage per test ────────────────────────────────────────


@pytest.fixture(autouse=True)
def _clean_storage(monkeypatch, tmp_path):
    """Redirect processed-image storage to a temp directory for test isolation.

    Also empties the in-memory metadata dicts so tests start clean.
    """
    storage_dir = tmp_path / "processed"
    storage_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("main.STORAGE_DIR", storage_dir)
    monkeypatch.setattr("main._METADATA_FILE", storage_dir / "metadata.json")
    monkeypatch.setattr(
        "main._DISTRIBUTION_METADATA_FILE",
        storage_dir / "distribution_metadata.json",
    )
    import main as main_mod

    main_mod._processed_metadata.clear()
    main_mod._distribution_metadata.clear()


# ── Helpers ──────────────────────────────────────────────────────────────────


def _make_image_bytes(
    size=(100, 100), color=(255, 0, 0), fmt="PNG"
) -> bytes:
    """Create a Pillow image and return its bytes."""
    img = Image.new("RGB", size, color=color)
    buf = BytesIO()
    img.save(buf, format=fmt)
    buf.seek(0)
    return buf.getvalue()


def _upload(
    image_bytes: bytes | None = None,
    filename: str = "test.png",
    pipeline: list[dict] | None = None,
) -> any:
    """Helper to POST a processing request with a pipeline definition."""
    if image_bytes is None:
        image_bytes = _make_image_bytes()

    if pipeline is None:
        pipeline = [
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
        ]

    return client.post(
        "/api/images/process",
        files={"image": (filename, image_bytes, "image/png")},
        data={
            "pipeline": json.dumps(pipeline),
        },
    )


# ── Tests: root ──────────────────────────────────────────────────────────────


class TestReadRoot:
    """GET /"""

    def test_read_root(self):
        response = client.get("/")
        assert response.status_code == 200
        assert response.json() == {"message": "Hello World"}


# ── Tests: process ───────────────────────────────────────────────────────────


class TestProcessImageEndpoint:
    """POST /api/images/process"""

    def test_process_image_success(self):
        """Valid request returns JSON with resultId and downloadUrl."""
        response = _upload()
        assert response.status_code == 200
        data = response.json()
        assert "resultId" in data
        assert data["type"] == "image/avif"
        assert data["size"] > 0
        assert data["downloadUrl"].startswith("/api/images/")
        assert data["downloadUrl"].endswith("/download")

    def test_process_image_downloadable(self):
        """The resultId can be used to download the processed image."""
        process_resp = _upload()
        assert process_resp.status_code == 200
        data = process_resp.json()

        download_resp = client.get(data["downloadUrl"])
        assert download_resp.status_code == 200
        assert download_resp.headers["content-type"] == "image/avif"

        # Verify it's a valid image
        result_img = Image.open(BytesIO(download_resp.content))
        assert result_img.format == "AVIF"

    def test_process_image_with_watermark_remover(self):
        """Pipeline with wm_remover produces a downloadable AVIF."""
        response = _upload(pipeline=[
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
        ])
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "image/avif"

        dl = client.get(data["downloadUrl"])
        assert dl.status_code == 200
        result = Image.open(BytesIO(dl.content))
        assert result.format == "AVIF"

    def test_process_image_with_avif_quality(self):
        """Quality setting should be accepted by avif_fmt."""
        response = _upload(pipeline=[
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 50}},
        ])
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "image/avif"

    def test_process_image_returns_display_name(self):
        """Display name is derived from the original filename."""
        img_bytes = _make_image_bytes()
        response = _upload(image_bytes=img_bytes, filename="my-photo.png")
        assert response.status_code == 200
        data = response.json()
        assert data["name"].startswith("my-photo-processed")

    # ── Error handling ────────────────────────────────────────────────

    def test_missing_image_file(self):
        """Request without image file returns 422."""
        response = client.post(
            "/api/images/process",
            data={
                "pipeline": json.dumps(
                    [{"step_id": "wm_remover", "config": {}}]
                ),
            },
        )
        assert response.status_code == 422

    def test_missing_pipeline(self):
        """Request without pipeline field returns 422."""
        img_bytes = _make_image_bytes()
        response = client.post(
            "/api/images/process",
            files={"image": ("test.png", img_bytes, "image/png")},
        )
        assert response.status_code == 422

    def test_invalid_pipeline_json(self):
        """Invalid JSON in pipeline returns 422."""
        img_bytes = _make_image_bytes()
        response = client.post(
            "/api/images/process",
            files={"image": ("test.png", img_bytes, "image/png")},
            data={"pipeline": "not-valid-json"},
        )
        assert response.status_code == 422

    def test_pipeline_not_a_list(self):
        """Pipeline JSON must be an array."""
        img_bytes = _make_image_bytes()
        response = client.post(
            "/api/images/process",
            files={"image": ("test.png", img_bytes, "image/png")},
            data={"pipeline": json.dumps({"step_id": "wm_remover"})},
        )
        assert response.status_code == 422

    def test_pipeline_empty_list(self):
        """Empty pipeline returns 422."""
        img_bytes = _make_image_bytes()
        response = client.post(
            "/api/images/process",
            files={"image": ("test.png", img_bytes, "image/png")},
            data={"pipeline": json.dumps([])},
        )
        assert response.status_code == 422

    def test_unknown_step_id(self):
        """Unknown step ID returns 400."""
        img_bytes = _make_image_bytes()
        response = _upload(
            image_bytes=img_bytes,
            pipeline=[{"step_id": "nonexistent", "config": {}}],
        )
        assert response.status_code == 400
        assert "Unknown step ID" in response.text

    def test_invalid_step_config_type(self):
        """Config with wrong types returns 422."""
        img_bytes = _make_image_bytes()
        response = _upload(
            image_bytes=img_bytes,
            pipeline=[
                {"step_id": "wm_remover", "config": {}},
                {
                    "step_id": "avif_fmt",
                    "config": {"quality": "not-a-number"},
                },
            ],
        )
        assert response.status_code == 422
        assert "Invalid config" in response.text

    def test_no_processor_pipeline(self):
        """Pipeline without a processor step returns 422."""
        img_bytes = _make_image_bytes()
        response = _upload(
            image_bytes=img_bytes,
            pipeline=[
                {"step_id": "avif_fmt", "config": {"quality": 85}}
            ],
        )
        assert response.status_code == 422
        assert "at least one Processor" in response.text

    def test_invalid_image_file(self):
        """Uploading a non-image file returns 400."""
        response = client.post(
            "/api/images/process",
            files={
                "image": (
                    "notimage.txt",
                    b"this is not an image",
                    "text/plain",
                )
            },
            data={
                "pipeline": json.dumps([
                    {"step_id": "wm_remover", "config": {}},
                    {"step_id": "avif_fmt", "config": {"quality": 85}},
                ]),
            },
        )
        assert response.status_code == 400
        assert "not a valid image" in response.text.lower()

    def test_watermark_removal_and_avif(self):
        """Pipeline with wm_remover + avif_fmt."""
        response = _upload(pipeline=[
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
        ])
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "image/avif"
        assert data["size"] > 0


# ── Tests: download ──────────────────────────────────────────────────────────


class TestDownloadProcessedImage:
    """GET /api/images/{image_id}/download"""

    def test_download_existing_image(self):
        """Downloading a known processed image returns the file."""
        process_resp = _upload()
        data = process_resp.json()

        response = client.get(data["downloadUrl"])
        assert response.status_code == 200
        assert response.headers["content-type"] == data["type"]
        assert int(response.headers.get("content-length", 0)) == data["size"]

    def test_download_nonexistent_image(self):
        """Downloading a nonexistent resultId returns 404."""
        response = client.get("/api/images/nonexistent-uuid/download")
        assert response.status_code == 404

    def test_download_deleted_image(self):
        """Downloading a deleted image returns 404."""
        process_resp = _upload()
        data = process_resp.json()

        # Delete it first
        client.delete(f"/api/images/{data['resultId']}")

        # Then try to download
        response = client.get(data["downloadUrl"])
        assert response.status_code == 404


# ── Tests: delete ────────────────────────────────────────────────────────────


class TestDeleteProcessedImage:
    """DELETE /api/images/{image_id}"""

    def test_delete_existing_image(self):
        """Deleting an existing image returns 204 and removes the file."""
        process_resp = _upload()
        data = process_resp.json()

        response = client.delete(f"/api/images/{data['resultId']}")
        assert response.status_code == 204

        # Verify it's gone
        dl_response = client.get(data["downloadUrl"])
        assert dl_response.status_code == 404

    def test_delete_nonexistent_image(self):
        """Deleting a nonexistent image returns 204 (idempotent)."""
        response = client.delete("/api/images/nonexistent-uuid")
        assert response.status_code == 204

    def test_delete_twice_is_idempotent(self):
        """Deleting the same image twice returns 204 both times."""
        process_resp = _upload()
        data = process_resp.json()

        first = client.delete(f"/api/images/{data['resultId']}")
        assert first.status_code == 204


# ═══════════════════════════════════════════════════════════════════════════
# ── Distribution tests
# ═══════════════════════════════════════════════════════════════════════════


class TestDistributionEndpoint:
    """POST /api/images/process with SRCSet distribution step."""

    def test_srcset_distribution_returns_zip(self):
        """Pipeline with SRCSet distribution returns zip as primary download."""
        pipeline = [
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
            {"step_id": "srcset_dist", "config": {"sizes": [200, 400]}},
        ]
        response = _upload(pipeline=pipeline)
        assert response.status_code == 200
        data = response.json()

        # Primary download should be a zip, not the AVIF
        assert data["type"] == "application/zip"
        assert data["name"].endswith(".zip")
        assert data["size"] > 0
        assert "distributions" in data
        assert "srcset" in data.get("distributions", {}).get("srcset_dist", {}).get("type", "")
        assert "primaryImage" in data
        assert data["primaryImage"]["type"] == "image/avif"

    def test_srcset_distribution_download_is_zip(self):
        """The primary download URL should serve a zip file."""
        pipeline = [
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
            {"step_id": "srcset_dist", "config": {"sizes": [100, 200]}},
        ]
        resp = _upload(pipeline=pipeline)
        assert resp.status_code == 200
        data = resp.json()

        # Download the primary result
        dl_resp = client.get(data["downloadUrl"])
        assert dl_resp.status_code == 200
        assert dl_resp.headers["content-type"] == "application/zip"

        # Verify it is actually a zip file with images
        import zipfile

        with zipfile.ZipFile(BytesIO(dl_resp.content)) as zf:
            names = zf.namelist()
            assert len(names) > 0
            # Should contain image files for each size (uses formatter format, e.g. .avif)
            image_files = [n for n in names if any(n.endswith(ext) for ext in (".png", ".jpg", ".avif", ".webp"))]
            assert len(image_files) >= 2
            # Should contain HTML and manifest
            assert "index.html" in names
            assert "manifest.json" in names

    def test_srcset_distribution_has_secondary_avif(self):
        """The primaryImage field should allow downloading the individual AVIF."""
        pipeline = [
            {"step_id": "wm_remover", "config": {}},
            {"step_id": "avif_fmt", "config": {"quality": 85}},
            {"step_id": "srcset_dist", "config": {"sizes": [100]}},
        ]
        resp = _upload(pipeline=pipeline)
        assert resp.status_code == 200
        data = resp.json()

        # The secondary image should be downloadable
        img_url = data["primaryImage"]["downloadUrl"]
        img_resp = client.get(img_url)
        assert img_resp.status_code == 200
        assert img_resp.headers["content-type"] == "image/avif"

    def test_plain_pipeline_no_distribution(self):
        """Pipeline without distribution should work as before."""
        response = _upload()
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "image/avif"
        assert "distributions" not in data
        assert "primaryImage" not in data

        second = client.delete(f"/api/images/{data['resultId']}")
        assert second.status_code == 204


# ── Tests: v0.5.0 editor pipeline ────────────────────────────────────────────


class TestEditorPipelineEndpoint:
    """End-to-end API checks for the new editor steps, WebP and EXIF handling."""

    def test_editor_pipeline_to_webp(self):
        """Crop + rotate/flip + grayscale + WebP through POST /api/images/process."""
        img_bytes = _make_image_bytes(size=(120, 80), color=(200, 100, 50))
        pipeline = [
            {"step_id": "crop", "config": {"aspect": "1:1", "anchor": "center", "scale": 100}},
            {"step_id": "rotate_flip", "config": {"angle": 90, "flip_horizontal": True, "flip_vertical": False}},
            {"step_id": "color_adjust", "config": {"grayscale": True}},
            {"step_id": "webp_fmt", "config": {"quality": 80}},
        ]
        resp = _upload(image_bytes=img_bytes, filename="foto.png", pipeline=pipeline)
        assert resp.status_code == 200
        data = resp.json()
        assert data["type"] == "image/webp"
        assert data["name"].endswith(".webp")

        dl = client.get(data["downloadUrl"])
        assert dl.status_code == 200
        assert dl.headers["content-type"] == "image/webp"
        with Image.open(BytesIO(dl.content)) as out:
            assert out.format == "WEBP"
            assert out.size == (80, 80)
            r, g, b = out.convert("RGB").getpixel((0, 0))
            assert abs(r - g) <= 10 and abs(g - b) <= 10

    def test_exif_orientation_auto_applied_on_upload(self):
        """A JPEG with EXIF orientation 6 is decoded upright before the pipeline."""
        img = Image.new("RGB", (30, 20), (10, 120, 220))
        exif = Image.Exif()
        exif[0x0112] = 6
        buf = BytesIO()
        img.save(buf, format="JPEG", exif=exif)
        pipeline = [
            {"step_id": "rotate_flip", "config": {"angle": 0}},
            {"step_id": "webp_fmt", "config": {"quality": 90}},
        ]
        resp = _upload(image_bytes=buf.getvalue(), filename="foto.jpg", pipeline=pipeline)
        assert resp.status_code == 200
        data = resp.json()
        dl = client.get(data["downloadUrl"])
        assert dl.status_code == 200
        with Image.open(BytesIO(dl.content)) as out:
            assert out.size == (20, 30)

    def test_svg_upload_is_rejected(self):
        """SVG is not supported by Pillow and must fail with a clear 400."""
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>'
        pipeline = [
            {"step_id": "resize", "config": {"preset": "1920x1080", "mode": "fit"}},
            {"step_id": "png_fmt", "config": {"quality": 6}},
        ]
        resp = _upload(image_bytes=svg, filename="icon.svg", pipeline=pipeline)
        assert resp.status_code == 400


# ── Tests: pipeline recipes endpoint ─────────────────────────────────────────


class TestPipelineExamplesEndpoint:
    """GET /api/pipeline-examples"""

    def test_lists_valid_recipes(self):
        response = client.get("/api/pipeline-examples")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 8
        examples = data["examples"]
        assert {
            "web_avif",
            "responsive_srcset",
            "favicon_package",
            "watermark_removal_avif",
            "ai_upscale_avif",
            "background_removal_png",
            "webp_edit_export",
            "square_avatar_webp",
        } <= set(examples)
        for key, ex in examples.items():
            assert ex["valid"] is True, f"{key}: {ex.get('validationError')}"
            assert ex["description"]
            assert ex["steps"]
            assert all("step_id" in s and "config" in s for s in ex["steps"])
        square = examples["square_avatar_webp"]["steps"]
        assert square[0]["step_id"] == "crop"
        assert square[-1]["step_id"] == "webp_fmt"

    def test_recipes_include_normalized_defaults(self):
        data = client.get("/api/pipeline-examples").json()
        webp_edit = data["examples"]["webp_edit_export"]["steps"]
        assert [s["step_id"] for s in webp_edit] == [
            "rotate_flip",
            "crop",
            "color_adjust",
            "webp_fmt",
        ]
        assert "scale" in webp_edit[1]["config"]
