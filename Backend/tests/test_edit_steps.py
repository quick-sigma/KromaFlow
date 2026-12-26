"""Tests for the v0.5.0 editor steps, WebP output, EXIF auto-orientation and schemas.

Covers:
* :class:`RotateFlipConfig` / :class:`RotateFlipProcessor` / :class:`RotateFlipStep`
* :class:`CropConfig` / :class:`CropProcessor` / :class:`CropStep`
* :class:`ColorConfig` / :class:`ColorProcessor` / :class:`ColorStep`
* :class:`WebPConfig` / :class:`WebPOutputFormatter` / :class:`WebPOutputFormatterStep`
* EXIF auto-orientation helper (:func:`image_io.open_image_auto_oriented`)
* Editable number-list schema for srcset/favicon ``sizes``
* Pipeline integration and ICO extension mapping.
"""

from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
from PIL import Image
from pydantic import BaseModel, ValidationError

import steps_config  # noqa: F401  # register all steps
from color_step import ColorConfig, ColorProcessor, ColorStep
from crop_step import CropConfig, CropProcessor, CropStep
from favicon_distribution import FaviconDistributionConfig
from frontend_types import number_list_field
from image_formatters import (
    WebPConfig,
    WebPOutputFormatter,
    WebPOutputFormatterStep,
)
from image_io import open_image_auto_oriented
from real_esrgan_step import RealESRGANConfig
from rotate_flip_step import RotateFlipConfig, RotateFlipProcessor, RotateFlipStep
from srcset_distribution import SRCSetDistributionConfig
from step import Pipeline, StepVariant, _step_id_map


# ── Helpers ───────────────────────────────────────────────────────────────────


def pixels(img: Image.Image) -> list[tuple[int, ...]]:
    """Row-major pixel list without the deprecated ``getdata()``."""
    w, h = img.size
    return [img.getpixel((x, y)) for y in range(h) for x in range(w)]


def quad_image() -> Image.Image:
    """2×2 quadrants: TL red, TR green, BL blue, BR white."""
    img = Image.new("RGB", (2, 2))
    img.putdata([(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 255)])
    return img


def coord_image(w: int = 400, h: int = 300) -> Image.Image:
    """RGB image whose pixel (x, y) encodes its coordinates."""
    img = Image.new("RGB", (w, h))
    img.putdata([(x % 256, y % 256, 0) for y in range(h) for x in range(w)])
    return img


# ── Rotate & Flip ─────────────────────────────────────────────────────────────


class TestRotateFlip:
    def test_step_registered_and_repeatable(self):
        assert "rotate_flip" in _step_id_map
        step = _step_id_map["rotate_flip"]()
        assert step.variant == StepVariant.PROCESSOR
        assert step.repeatable is True
        assert step.id == "rotate_flip"
        assert "angle" in step.config_schema.model_json_schema()["properties"]

    def test_default_is_identity_copy(self):
        img = quad_image()
        out = RotateFlipProcessor().process(img, RotateFlipConfig())
        assert out is not img
        assert pixels(out) == pixels(img)

    def test_rotate_clockwise_quadrants(self):
        img = quad_image()
        p = RotateFlipProcessor()
        assert pixels(p.process(img, RotateFlipConfig(angle=90))) == [
            (0, 0, 255), (255, 0, 0), (255, 255, 255), (0, 255, 0)
        ]
        assert pixels(p.process(img, RotateFlipConfig(angle=180))) == [
            (255, 255, 255), (0, 0, 255), (0, 255, 0), (255, 0, 0)
        ]
        assert pixels(p.process(img, RotateFlipConfig(angle=270))) == [
            (0, 255, 0), (255, 255, 255), (255, 0, 0), (0, 0, 255)
        ]

    def test_rotate_swaps_dimensions(self):
        img = Image.new("RGB", (3, 2), (1, 2, 3))
        out = RotateFlipProcessor().process(img, RotateFlipConfig(angle=90))
        assert out.size == (2, 3)
        out180 = RotateFlipProcessor().process(img, RotateFlipConfig(angle=180))
        assert out180.size == (3, 2)

    def test_flip_horizontal_and_vertical(self):
        img = quad_image()
        p = RotateFlipProcessor()
        assert pixels(p.process(img, RotateFlipConfig(flip_horizontal=True))) == [
            (0, 255, 0), (255, 0, 0), (255, 255, 255), (0, 0, 255)
        ]
        assert pixels(p.process(img, RotateFlipConfig(flip_vertical=True))) == [
            (0, 0, 255), (255, 255, 255), (255, 0, 0), (0, 255, 0)
        ]

    def test_combined_rotate_and_flip(self):
        out = RotateFlipProcessor().process(
            quad_image(),
            RotateFlipConfig(angle=90, flip_horizontal=True, flip_vertical=True),
        )
        # 90 CW then H flip then V flip (= 180 of the 90° result)
        assert pixels(out) == [
            (0, 255, 0), (255, 255, 255), (255, 0, 0), (0, 0, 255)
        ]

    def test_invalid_angle_rejected(self):
        with pytest.raises(ValidationError):
            RotateFlipConfig(angle=45)

    def test_does_not_mutate_input(self):
        img = quad_image()
        before = pixels(img)
        RotateFlipProcessor().process(img, RotateFlipConfig(angle=90))
        assert pixels(img) == before

    def test_step_execute(self):
        out = RotateFlipStep().execute(quad_image(), RotateFlipConfig(angle=90))
        assert out.size == (2, 2)
        assert out.getpixel((0, 0)) == (0, 0, 255)


# ── Crop ──────────────────────────────────────────────────────────────────────


class TestCrop:
    def test_step_registered_and_repeatable(self):
        assert "crop" in _step_id_map
        step = _step_id_map["crop"]()
        assert step.variant == StepVariant.PROCESSOR
        assert step.repeatable is True
        props = step.config_schema.model_json_schema()["properties"]
        assert {"aspect", "anchor", "scale"} <= set(props)

    def test_square_center(self):
        img = coord_image(400, 300)
        out = CropProcessor().process(img, CropConfig(aspect="1:1", anchor="center", scale=100))
        assert out.size == (300, 300)
        assert out.getpixel((0, 0)) == img.getpixel((50, 0))

    def test_wide_aspect(self):
        img = coord_image(400, 300)
        out = CropProcessor().process(img, CropConfig(aspect="16:9", anchor="center", scale=100))
        # 400 / (16/9) = 225
        assert out.size == (400, 225)
        # Base crop is centered vertically: top = (300-225)//2 = 37
        assert out.getpixel((0, 0)) == img.getpixel((0, 37))

    def test_anchor_top_and_scale(self):
        img = coord_image(400, 300)
        out = CropProcessor().process(img, CropConfig(aspect="1:1", anchor="top", scale=50))
        # base 300×300 at x=50; crop 150×150 anchored top → left=125, top=0
        assert out.size == (150, 150)
        assert out.getpixel((0, 0)) == img.getpixel((125, 0))

    def test_free_aspect_scale_and_anchor(self):
        img = coord_image(400, 300)
        out = CropProcessor().process(img, CropConfig(aspect="free", anchor="bottom_right", scale=50))
        assert out.size == (200, 150)
        assert out.getpixel((0, 0)) == img.getpixel((200, 150))

    def test_free_100_is_identity_copy(self):
        img = coord_image(40, 30)
        out = CropProcessor().process(img, CropConfig(aspect="free", anchor="center", scale=100))
        assert out.size == img.size
        assert pixels(out) == pixels(img)
        assert out is not img

    def test_invalid_scale_rejected(self):
        with pytest.raises(ValidationError):
            CropConfig(scale=5)
        with pytest.raises(ValidationError):
            CropConfig(scale=101)
        with pytest.raises(ValidationError):
            CropConfig(aspect="5:4")

    def test_step_execute(self):
        out = CropStep().execute(coord_image(400, 300), CropConfig(aspect="1:1", scale=100))
        assert out.size == (300, 300)


# ── Color Adjust ──────────────────────────────────────────────────────────────


class TestColorAdjust:
    def test_step_registered_and_repeatable(self):
        assert "color_adjust" in _step_id_map
        step = _step_id_map["color_adjust"]()
        assert step.variant == StepVariant.PROCESSOR
        assert step.repeatable is True
        props = step.config_schema.model_json_schema()["properties"]
        assert {"brightness", "contrast", "saturation", "sharpness", "grayscale"} <= set(props)

    def test_defaults_are_noop_copy(self):
        img = Image.new("RGB", (4, 4), (100, 150, 200))
        out = ColorProcessor().process(img, ColorConfig())
        assert out is not img
        assert pixels(out) == pixels(img)

    def test_brightness(self):
        img = Image.new("RGB", (2, 2), (100, 100, 100))
        p = ColorProcessor()
        assert p.process(img, ColorConfig(brightness=100)).getpixel((0, 0)) == (200, 200, 200)
        assert p.process(img, ColorConfig(brightness=-100)).getpixel((0, 0)) == (0, 0, 0)

    def test_saturation_minus_100_grayscales(self):
        img = Image.new("RGB", (2, 2), (255, 0, 0))
        out = ColorProcessor().process(img, ColorConfig(saturation=-100))
        r, g, b = out.getpixel((0, 0))
        assert r == g == b

    def test_grayscale_switch_keeps_alpha(self):
        img = Image.new("RGBA", (3, 3), (255, 0, 0, 128))
        out = ColorProcessor().process(img, ColorConfig(grayscale=True))
        assert out.mode == "RGBA"
        r, g, b, a = out.getpixel((0, 0))
        assert r == g == b
        assert a == 128

    def test_rgba_alpha_preserved_by_enhance(self):
        img = Image.new("RGBA", (2, 2), (100, 100, 100, 77))
        out = ColorProcessor().process(img, ColorConfig(brightness=50, contrast=20, sharpness=10))
        assert out.mode == "RGBA"
        assert out.getpixel((0, 0))[3] == 77

    def test_sharpness_changes_pattern(self):
        img = Image.new("RGB", (7, 7), (100, 100, 100))
        for y in range(7):
            for x in range(4, 7):
                img.putpixel((x, y), (160, 160, 160))
        p = ColorProcessor()
        sharp = p.process(img, ColorConfig(sharpness=100))
        blur = p.process(img, ColorConfig(sharpness=-100))
        assert pixels(sharp) != pixels(img)
        assert pixels(blur) != pixels(img)

    def test_bounds_validation(self):
        with pytest.raises(ValidationError):
            ColorConfig(brightness=101)
        with pytest.raises(ValidationError):
            ColorConfig(saturation=-101)

    def test_step_execute(self):
        img = Image.new("RGB", (2, 2), (100, 100, 100))
        out = ColorStep().execute(img, ColorConfig(brightness=100))
        assert out.getpixel((0, 0)) == (200, 200, 200)


# ── WebP output ──────────────────────────────────────────────────────────────


class TestWebPOutput:
    def test_step_registered(self):
        assert "webp_fmt" in _step_id_map
        step = _step_id_map["webp_fmt"]()
        assert step.variant == StepVariant.OUTPUT_FORMATTER
        assert step.default_format == "webp"
        assert step.config_schema is WebPConfig

    def test_format_output_rgb(self):
        img = Image.new("RGB", (8, 6), (10, 120, 200))
        data, ctype = WebPOutputFormatter().format_output(img, "webp", quality=90)
        assert ctype == "image/webp"
        assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        with Image.open(BytesIO(data)) as decoded:
            assert decoded.format == "WEBP"
            assert decoded.size == (8, 6)

    def test_format_output_rgba_keeps_alpha(self):
        img = Image.new("RGBA", (4, 4), (255, 0, 0, 0))
        data, ctype = WebPOutputFormatter().format_output(img, "webp", quality=100)
        assert ctype == "image/webp"
        with Image.open(BytesIO(data)) as decoded:
            assert decoded.mode == "RGBA"
            assert decoded.getpixel((0, 0))[3] == 0

    def test_format_output_grayscale_and_default_quality(self):
        img = Image.new("L", (4, 4), 128)
        data, ctype = WebPOutputFormatter().format_output(img, "webp")
        assert ctype == "image/webp"
        with Image.open(BytesIO(data)) as decoded:
            assert decoded.size == (4, 4)

    def test_rejects_other_formats(self):
        img = Image.new("RGB", (2, 2))
        with pytest.raises(ValueError):
            WebPOutputFormatter().format_output(img, "png")

    def test_config_validation(self):
        assert WebPConfig().quality == 85
        with pytest.raises(ValidationError):
            WebPConfig(quality=101)
        with pytest.raises(ValidationError):
            WebPConfig(quality=-1)

    def test_step_through_pipeline(self):
        img = coord_image(120, 80)
        pipeline = Pipeline([
            CropStep(), RotateFlipStep(), ColorStep(), WebPOutputFormatterStep()
        ])
        data, ctype = pipeline.execute(img, {
            "crop": CropConfig(aspect="1:1"),
            "rotate_flip": RotateFlipConfig(angle=90),
            "color_adjust": ColorConfig(grayscale=True),
            "webp_fmt": WebPConfig(quality=80),
        })
        assert ctype == "image/webp"
        with Image.open(BytesIO(data)) as decoded:
            assert decoded.size == (80, 80)


# ── EXIF auto-orientation ────────────────────────────────────────────────────


class TestExifAutoOrientation:
    def test_orientation_6_rotates_landscape_to_portrait(self):
        img = Image.new("RGB", (3, 2), (10, 20, 30))
        exif = Image.Exif()
        exif[0x0112] = 6
        buf = BytesIO()
        img.save(buf, format="JPEG", exif=exif)
        out = open_image_auto_oriented(buf.getvalue())
        assert out.size == (2, 3)

    def test_image_without_exif_keeps_dimensions(self):
        img = Image.new("RGB", (3, 2), (10, 20, 30))
        buf = BytesIO()
        img.save(buf, format="PNG")
        out = open_image_auto_oriented(buf.getvalue())
        assert out.size == (3, 2)
        assert out.getpixel((0, 0)) == (10, 20, 30)


# ── Schemas and misc integration ─────────────────────────────────────────────


class TestSchemasAndIntegration:
    def test_number_list_field_schema(self):
        class Dummy(BaseModel):
            sizes: list[int] = number_list_field(
                default=[32, 64], suggested=[16, 32, 64, 128],
                min_value=8, max_value=512, title="Sizes", description="desc",
            )

        schema = Dummy.model_json_schema()["properties"]["sizes"]
        assert schema["frontend_type"] == "number_list"
        assert schema["ui_options"]["suggested"] == [16, 32, 64, 128]
        assert schema["ui_options"]["min"] == 8
        assert schema["ui_options"]["max"] == 512
        assert schema.get("minItems") == 1

    def test_srcset_sizes_editable_schema_and_validation(self):
        schema = SRCSetDistributionConfig.model_json_schema()["properties"]["sizes"]
        assert schema["frontend_type"] == "number_list"
        assert 320 in schema["ui_options"]["suggested"]
        assert 2560 in schema["ui_options"]["suggested"]
        # dedup + sort + drop out-of-range
        cfg = SRCSetDistributionConfig(sizes=[800, 400, 800, 0, 9000])
        assert cfg.sizes == [400, 800]
        with pytest.raises(ValidationError):
            SRCSetDistributionConfig(sizes=[])
        with pytest.raises(ValidationError):
            SRCSetDistributionConfig(sizes=[0, 9000])

    def test_favicon_sizes_editable_schema_and_validation(self):
        schema = FaviconDistributionConfig.model_json_schema()["properties"]["sizes"]
        assert schema["frontend_type"] == "number_list"
        assert 512 in schema["ui_options"]["suggested"]
        cfg = FaviconDistributionConfig(sizes=[64, 32, 64, 5000])
        assert cfg.sizes == [32, 64]
        with pytest.raises(ValidationError):
            FaviconDistributionConfig(sizes=[])

    def test_real_esrgan_has_no_denoise_control(self):
        schema = RealESRGANConfig.model_json_schema()["properties"]
        assert "denoise_enabled" not in schema
        assert RealESRGANConfig().scale == 4
        # Old saved configs that still carry denoise_enabled keep validating.
        cfg = RealESRGANConfig(scale=2, denoise_enabled=False)
        assert cfg.scale == 2

    def test_all_expected_steps_registered(self):
        for sid in (
            "rotate_flip", "crop", "color_adjust", "webp_fmt",
            "resize", "adjust", "avif_fmt", "png_fmt", "jpeg_fmt", "ico_fmt",
        ):
            assert sid in _step_id_map

    def test_ico_extension_mapping(self):
        from main import _ext_from_content_type

        assert _ext_from_content_type("image/x-icon") == ".ico"
        assert _ext_from_content_type("image/webp") == ".webp"
