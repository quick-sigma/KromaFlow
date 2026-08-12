"""Background Removal pipeline step — wraps the BRIA RMBG-1.4 processor.

This module registers a :class:`~step.Step` around
:class:`~bg_removal.BackgroundRemovalProcessor` so the frontend can add
background removal to a pipeline.  Model loading is deferred until the
first execution (lazy).
"""

from __future__ import annotations

from PIL import Image as PILImage
from pydantic import BaseModel

from bg_removal import BackgroundRemovalProcessor
from step import Step, StepVariant, register


class BackgroundRemovalConfig(BaseModel):
    """Configuration for the Background Removal step.

    No user-configurable options; removal runs whenever the step is
    present in the pipeline.
    """

    pass


@register(
    id="bg_removal",
    name="Background Removal",
    description="Remove the background from an image using the BRIA RMBG-1.4 model",
    version="1.0.0",
)
class BackgroundRemovalStep(Step[BackgroundRemovalConfig]):
    """Wraps :class:`~bg_removal.BackgroundRemovalProcessor` as a pipeline step."""

    def __init__(self) -> None:
        super().__init__(
            component=BackgroundRemovalProcessor(),
            variant=StepVariant.PROCESSOR,
            id="bg_removal",
            name="Background Removal",
            description="Remove the background from an image using the BRIA RMBG-1.4 model",
            version="1.0.0",
            config_schema=BackgroundRemovalConfig,
        )

    def execute(
        self,
        image: PILImage.Image,
        config: BackgroundRemovalConfig | None = None,
        /,
        **kwargs,
    ) -> PILImage.Image:
        """Always run background removal when this step is in the pipeline."""
        return self._component.process(image, None)
