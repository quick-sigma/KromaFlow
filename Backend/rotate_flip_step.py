"""Rotate & Flip pipeline step — lossless 90° rotation and mirroring.

* :class:`RotateFlipConfig` — rotation angle (clockwise 0/90/180/270) and
  optional horizontal/vertical mirror switches.
* :class:`RotateFlipProcessor` — core ``Processor`` implementation using
  Pillow transposes (no resampling, so pixels stay exact).
* :class:`RotateFlipStep` — registered ``Step`` wrapper.
"""

from __future__ import annotations

from typing import Literal

from PIL import Image as PILImage
from PIL import ImageOps
from pydantic import BaseModel

from base import Processor
from frontend_types import dropdown_field, switch_field
from step import Step, StepVariant, register

RotationAngle = Literal[0, 90, 180, 270]
"""Clockwise rotation angle in degrees."""


class RotateFlipConfig(BaseModel):
    """Configuration for the Rotate & Flip processor."""

    angle: RotationAngle = dropdown_field(
        default=0,
        options=[0, 90, 180, 270],
        title="Rotation (clockwise)",
        description="Rotate the image clockwise by 90°, 180° or 270°.",
    )

    flip_horizontal: bool = switch_field(
        default=False,
        title="Flip horizontally",
        description="Mirror the image left ↔ right.",
    )

    flip_vertical: bool = switch_field(
        default=False,
        title="Flip vertically",
        description="Mirror the image top ↔ bottom.",
    )


class RotateFlipProcessor(Processor):
    """Rotates in 90° steps and mirrors images without resampling."""

    _ROTATE_TRANSPOSE = {
        90: PILImage.Transpose.ROTATE_270,   # Pillow rotates counter-clockwise
        180: PILImage.Transpose.ROTATE_180,
        270: PILImage.Transpose.ROTATE_90,
    }

    def process(
        self,
        image: PILImage.Image,
        config: object | None = None,
    ) -> PILImage.Image:
        cfg = config if isinstance(config, RotateFlipConfig) else RotateFlipConfig()
        out = image
        transpose = self._ROTATE_TRANSPOSE.get(int(cfg.angle))
        if transpose is not None:
            out = out.transpose(transpose)
        if cfg.flip_horizontal:
            out = ImageOps.mirror(out)
        if cfg.flip_vertical:
            out = ImageOps.flip(out)
        return out if out is not image else image.copy()


@register(
    id="rotate_flip",
    name="Rotate & Flip",
    description=(
        "Rotate an image clockwise in 90° steps and optionally mirror it "
        "horizontally and/or vertically."
    ),
    version="1.0.0",
)
class RotateFlipStep(Step[RotateFlipConfig]):
    """Pipeline step that rotates and/or mirrors an image."""

    def __init__(self) -> None:
        super().__init__(
            component=RotateFlipProcessor(),
            variant=StepVariant.PROCESSOR,
            id="rotate_flip",
            name="Rotate & Flip",
            description=(
                "Rotate an image clockwise in 90° steps and optionally mirror it "
                "horizontally and/or vertically."
            ),
            version="1.0.0",
            config_schema=RotateFlipConfig,
            repeatable=True,
        )

    def execute(
        self,
        image: PILImage.Image,
        config: RotateFlipConfig | None = None,
        /,
        **kwargs,
    ) -> PILImage.Image:
        return self._component.process(image, config)
