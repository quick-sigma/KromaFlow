"""Crop pipeline step — aspect-ratio crop with anchor and scale.

The crop is defined without pixel coordinates:

* ``aspect`` — target ratio (``free`` keeps the original proportions).
* ``anchor`` — where the crop is placed inside the image.
* ``scale`` — percentage (10–100) of the largest crop allowed by the
  aspect ratio.  ``100`` uses the full allowed crop; ``50`` keeps half.
"""

from __future__ import annotations

from typing import Literal

from PIL import Image as PILImage
from pydantic import BaseModel

from base import Processor
from frontend_types import dropdown_field, slider_field
from step import Step, StepVariant, register

CropAspect = Literal["free", "1:1", "4:3", "3:2", "16:9", "9:16"]
CropAnchor = Literal[
    "center",
    "top",
    "bottom",
    "left",
    "right",
    "top_left",
    "top_right",
    "bottom_left",
    "bottom_right",
]

_ASPECT_RATIOS: dict[str, float] = {
    "1:1": 1.0,
    "4:3": 4.0 / 3.0,
    "3:2": 3.0 / 2.0,
    "16:9": 16.0 / 9.0,
    "9:16": 9.0 / 16.0,
}

_ANCHORS: dict[str, tuple[float, float]] = {
    "center": (0.5, 0.5),
    "top": (0.5, 0.0),
    "bottom": (0.5, 1.0),
    "left": (0.0, 0.5),
    "right": (1.0, 0.5),
    "top_left": (0.0, 0.0),
    "top_right": (1.0, 0.0),
    "bottom_left": (0.0, 1.0),
    "bottom_right": (1.0, 1.0),
}


class CropConfig(BaseModel):
    """Configuration for the Crop processor."""

    aspect: CropAspect = dropdown_field(
        default="1:1",
        options=["free", "1:1", "4:3", "3:2", "16:9", "9:16"],
        title="Aspect Ratio",
        description="Target aspect ratio. 'free' keeps the original proportions "
        "and only applies the scale.",
    )

    anchor: CropAnchor = dropdown_field(
        default="center",
        options=list(_ANCHORS),
        title="Anchor",
        description="Where to position the crop inside the image.",
    )

    scale: int = slider_field(
        default=100,
        ge=10,
        le=100,
        title="Crop Scale (%)",
        description="Percentage of the largest crop allowed by the aspect ratio "
        "(100 = full crop, 50 = half).",
    )


class CropProcessor(Processor):
    """Crops images by aspect ratio, anchor and scale."""

    def process(
        self,
        image: PILImage.Image,
        config: object | None = None,
    ) -> PILImage.Image:
        cfg = config if isinstance(config, CropConfig) else CropConfig()
        w, h = image.size

        if cfg.aspect == "free":
            base_w, base_h = w, h
        else:
            ratio = _ASPECT_RATIOS[cfg.aspect]
            if w / h > ratio:
                base_h = h
                base_w = round(h * ratio)
            else:
                base_w = w
                base_h = round(w / ratio)
        base_w = max(1, min(w, base_w))
        base_h = max(1, min(h, base_h))

        scale = max(10, min(100, int(cfg.scale))) / 100.0
        crop_w = max(1, round(base_w * scale))
        crop_h = max(1, round(base_h * scale))

        base_x = (w - base_w) // 2
        base_y = (h - base_h) // 2
        ax, ay = _ANCHORS.get(cfg.anchor, (0.5, 0.5))
        left = base_x + round((base_w - crop_w) * ax)
        top = base_y + round((base_h - crop_h) * ay)
        right = left + crop_w
        bottom = top + crop_h

        if (left, top, right, bottom) == (0, 0, w, h):
            return image.copy()
        return image.crop((left, top, right, bottom))


@register(
    id="crop",
    name="Crop",
    description=(
        "Crop an image by aspect ratio (1:1, 4:3, 3:2, 16:9, 9:16 or free), "
        "anchor position and scale percentage."
    ),
    version="1.0.0",
)
class CropStep(Step[CropConfig]):
    """Pipeline step that crops an image."""

    def __init__(self) -> None:
        super().__init__(
            component=CropProcessor(),
            variant=StepVariant.PROCESSOR,
            id="crop",
            name="Crop",
            description=(
                "Crop an image by aspect ratio (1:1, 4:3, 3:2, 16:9, 9:16 or free), "
                "anchor position and scale percentage."
            ),
            version="1.0.0",
            config_schema=CropConfig,
            repeatable=True,
        )

    def execute(
        self,
        image: PILImage.Image,
        config: CropConfig | None = None,
        /,
        **kwargs,
    ) -> PILImage.Image:
        return self._component.process(image, config)
