"""Real-ESRGAN super-resolution pipeline step.

Wraps the Real-ESRGAN-General-x4v3 ONNX model (loaded lazily through
:class:`~model_manager.ModelManager`) as a :class:`~step.Step`.

The module only registers when ``onnxruntime`` is available; if it is
missing, importing this module raises ``ImportError`` and
:func:`steps_config` silently skips the step.
"""

from __future__ import annotations

import logging

import numpy as np
from PIL import Image as PILImage
from pydantic import BaseModel

from base import Processor
from frontend_types import dropdown_field, switch_field
from model_manager import ModelManager, ModelType
from step import Step, StepVariant, register

logger = logging.getLogger(__name__)

#: Real-ESRGAN expects inputs whose dimensions are multiples of this value.
_PAD_MOD = 4


class RealESRGANConfig(BaseModel):
    """Configuration for the Real-ESRGAN super-resolution processor.

    Attributes
    ----------
    scale : int
        Desired upscaling factor (2, 3, or 4).  The model natively
        upscales 4×; lower values apply a post-resize to the requested
        size.
    denoise_enabled : bool
        Unused in this implementation — kept for forward compatibility
        with future model versions that accept a denoise toggle.
    """

    scale: int = dropdown_field(
        default=4,
        options=[2, 3, 4],
        title="Scale",
        description="Upscaling factor (2x, 3x or 4x). The model natively "
        "upscales 4x; lower values apply a post-resize.",
    )

    denoise_enabled: bool = switch_field(
        default=False,
        title="Denoise",
        description="Apply denoising to reduce noise and compression "
        "artifacts. May soften fine details.",
    )


class RealESRGANProcessor(Processor):
    """Upscales an image using the Real-ESRGAN ONNX model."""

    def process(
        self,
        image: PILImage.Image,
        config: object | None = None,
    ) -> PILImage.Image:
        """Upscale *image* by *config.scale* (default 4×)."""
        cfg = config if isinstance(config, RealESRGANConfig) else RealESRGANConfig()

        session = ModelManager.get_instance().get_model(ModelType.REAL_ESRGAN)
        input_name = session.get_inputs()[0].name
        output_name = session.get_outputs()[0].name

        # ── Pre-process ────────────────────────────────────────────
        img = image.convert("RGB")
        arr = np.array(img, dtype=np.float32) / 255.0
        h, w = arr.shape[:2]

        # Pad to a multiple of _PAD_MOD (Real-ESRGAN inference requirement).
        pad_h = (_PAD_MOD - h % _PAD_MOD) % _PAD_MOD
        pad_w = (_PAD_MOD - w % _PAD_MOD) % _PAD_MOD
        if pad_h or pad_w:
            arr = np.pad(arr, ((0, pad_h), (0, pad_w), (0, 0)), mode="reflect")

        tensor = arr.transpose(2, 0, 1)[np.newaxis, ...].astype(np.float32)

        # ── Inference ──────────────────────────────────────────────
        out = session.run([output_name], {input_name: tensor})[0]  # (1, 3, H', W')
        out = np.clip(out, 0.0, 1.0)
        out_arr = out[0].transpose(1, 2, 0)
        out_img = PILImage.fromarray(
            (out_arr * 255.0).astype(np.uint8), mode="RGB"
        )

        # ── Post-process ───────────────────────────────────────────
        # Crop the padding that was added before inference.
        native_scale = out_img.width / (w + pad_w) if (w + pad_w) else 4.0
        out_img = out_img.crop(
            (0, 0, round(w * native_scale), round(h * native_scale))
        )

        # Re-scale to the requested factor if it differs from the native one.
        target_w = round(w * cfg.scale)
        target_h = round(h * cfg.scale)
        if (
            abs(native_scale - cfg.scale) > 0.01
            and (out_img.width, out_img.height) != (target_w, target_h)
        ):
            out_img = out_img.resize((target_w, target_h), PILImage.Resampling.LANCZOS)

        return out_img


@register(
    id="real_esrgan",
    name="Real-ESRGAN Upscaler",
    description="Upscale an image using Real-ESRGAN AI super-resolution",
    version="1.0.0",
)
class RealESRGANStep(Step[RealESRGANConfig]):
    """Wraps :class:`RealESRGANProcessor` as a pipeline step.

    Model loading is deferred until the first execution.
    """

    def __init__(self) -> None:
        super().__init__(
            component=RealESRGANProcessor(),
            variant=StepVariant.PROCESSOR,
            id="real_esrgan",
            name="Real-ESRGAN Upscaler",
            description="Upscale an image using Real-ESRGAN AI super-resolution",
            version="1.0.0",
            config_schema=RealESRGANConfig,
        )
