"""Frontend field helpers for pipeline step configuration schemas.

These helpers produce :func:`pydantic.Field` instances annotated with extra
JSON-Schema hints (``frontend_type``, ``ui_options``) that the frontend uses
to render the appropriate form control in the StepConfigDialog:

* :func:`slider_field` → integer/number range slider (``ge``/``le`` become
  ``minimum``/``maximum`` in the schema).
* :func:`dropdown_field` → select dropdown (optionally rendered as a radio
  group via ``ui_type="radiogroup"``).
* :func:`switch_field` → boolean toggle switch.
* :func:`number_list_field` → toggleable list of integers (e.g. image widths).
"""

from __future__ import annotations

from typing import Any

from pydantic import Field


def slider_field(
    *,
    default: int,
    ge: int | None = None,
    le: int | None = None,
    title: str,
    description: str,
) -> Any:
    """Return a ``Field`` rendered as a range slider in the frontend."""
    return Field(
        default=default,
        ge=ge,
        le=le,
        title=title,
        description=description,
        json_schema_extra={"frontend_type": "slider"},
    )


def dropdown_field(
    *,
    default: Any,
    options: list[Any],
    title: str,
    description: str,
    ui_type: str | None = None,
) -> Any:
    """Return a ``Field`` rendered as a dropdown (or radio group).

    The allowed values are derived from the annotated type (e.g. a
    ``Literal[...]``); *options* is kept for API compatibility and as a
    hint to tooling.
    """
    extra: dict[str, Any] = {"frontend_type": "dropdown"}
    if ui_type is not None:
        extra["ui_options"] = {"ui_type": ui_type}
    return Field(
        default=default,
        title=title,
        description=description,
        json_schema_extra=extra,
    )


def switch_field(
    *,
    default: bool,
    title: str,
    description: str,
) -> Any:
    """Return a ``Field`` rendered as a boolean toggle switch."""
    return Field(
        default=default,
        title=title,
        description=description,
        json_schema_extra={"frontend_type": "switch"},
    )


def number_list_field(
    *,
    default: list[int],
    suggested: list[int] | None = None,
    min_value: int | None = None,
    max_value: int | None = None,
    min_items: int = 1,
    title: str,
    description: str,
) -> Any:
    """Return a ``Field`` rendered as a toggleable number list in the frontend.

    ``suggested`` is exposed via ``ui_options`` so the UI can show quick
    toggle chips while still allowing custom values to be typed in.
    """
    ui_options: dict[str, Any] = {
        "suggested": list(suggested if suggested is not None else default),
    }
    if min_value is not None:
        ui_options["min"] = min_value
    if max_value is not None:
        ui_options["max"] = max_value
    return Field(
        default=list(default),
        title=title,
        description=description,
        min_length=min_items,
        json_schema_extra={"frontend_type": "number_list", "ui_options": ui_options},
    )
