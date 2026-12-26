"""Color Adjust pipeline step — brightness, contrast, saturation, sharpness.

Values are percentages relative to the original image:

* ``0`` = unchanged.
* ``-100`` = minimum effect (black for brightness, grayscale for saturation,
  maximum blur for sharpness).
* ``+100`` = double the effect.

``grayscale`` converts the final result to grayscale, preserving alpha.
"""

from __future__ import annotations

from PIL import Image as PILImage
from PIL import ImageEnhance, ImageOps
from pydantic import BaseModel

from base import Processor
from frontend_types import slider_field, switch_field
from step import Step, StepVariant, register


class ColorConfig(BaseModel):
    """Configuration for the Color Adjust processor."""

    brightness: int = slider_field(
        default=0,
        ge=-100,
        le=100,
        title="Brightness",
        description="-100 darkens to black, +100 doubles brightness (0 = unchanged).",
    )

    contrast: int = slider_field(
        default=0,
        ge=-100,
        le=100,
        title="Contrast",
        description="-100 flattens to mid-grey, +100 doubles contrast (0 = unchanged).",
    )

    saturation: int = slider_field(
        default=0,
        ge=-100,
        le=100,
        title="Saturation",
        description="-100 converts to grayscale, +100 doubles saturation (0 = unchanged).",
    )

    sharpness: int = slider_field(
        default=0,
        ge=-100,
        le=100,
        title="Sharpness",
        description="-100 blurs, +100 sharpens (0 = unchanged).",
    )

    grayscale: bool = switch_field(
        default=False,
        title="Grayscale",
        description="Convert the final image to grayscale (keeps transparency).",
    )


class ColorProcessor(Processor):
    """Adjusts brightness, contrast, saturation and sharpness with Pillow."""

    @staticmethod
    def _split_alpha(image: PILImage.Image) -> tuple[PILImage.Image, PILImage.Image | None]:
        """Return an RGB base image and its alpha channel when present."""
        alpha: PILImage.Image | None = None
        if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            alpha = rgba.getchannel("A")
            base = rgba.convert("RGB")
        elif image.mode == "L":
            base = image
        else:
            base = image.convert("RGB")
        return base, alpha

    @staticmethod
    def _to_grayscale(image: PILImage.Image) -> PILImage.Image:
        if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            gray = ImageOps.grayscale(rgba.convert("RGB"))
            return PILImage.merge("RGBA", (gray, gray, gray, rgba.getchannel("A")))
        gray = ImageOps.grayscale(image.convert("RGB"))
        return PILImage.merge("RGB", (gray, gray, gray))

    def process(
        self,
        image: PILImage.Image,
        config: object | None = None,
    ) -> PILImage.Image:
        cfg = config if isinstance(config, ColorConfig) else ColorConfig()
        out, alpha = self._split_alpha(image)

        if cfg.brightness:
            out = ImageEnhance.Brightness(out).enhance(max(0.0, 1.0 + cfg.brightness / 100.0))
        if cfg.contrast:
            out = ImageEnhance.Contrast(out).enhance(max(0.0, 1.0 + cfg.contrast / 100.0))
        if cfg.saturation and out.mode == "RGB":
            out = ImageEnhance.Color(out).enhance(max(0.0, 1.0 + cfg.saturation / 100.0))
        if cfg.sharpness:
            out = ImageEnhance.Sharpness(out).enhance(max(0.0, 1.0 + cfg.sharpness / 100.0))

        if alpha is not None:
            out = out.convert("RGBA")
            out.putalpha(alpha)

        if cfg.grayscale:
            out = self._to_grayscale(out)

        return out if out is not image else image.copy()


@register(
    id="color_adjust",
    name="Color Adjust",
    description=(
        "Adjust brightness, contrast, saturation and sharpness, with an "
        "optional grayscale conversion."
    ),
    version="1.0.0",
)
class ColorStep(Step[ColorConfig]):
    """Pipeline step that performs basic color and tone adjustments."""

    def __init__(self) -> None:
        super().__init__(
            component=ColorProcessor(),
            variant=StepVariant.PROCESSOR,
            id="color_adjust",
            name="Color Adjust",
            description=(
                "Adjust brightness, contrast, saturation and sharpness, with an "
                "optional grayscale conversion."
            ),
            version="1.0.0",
            config_schema=ColorConfig,
            repeatable=True,
        )

    def execute(
        self,
        image: PILImage.Image,
        config: ColorConfig | None = None,
        /,
        **kwargs,
    ) -> PILImage.Image:
        return self._component.process(image, config)
