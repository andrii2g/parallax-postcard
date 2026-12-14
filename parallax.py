"""Render three depth layers along a looping camera path."""

import math
from pathlib import Path

from PIL import Image


FRAME_COUNT = 60
FRAME_DURATION_MS = 50
DEPTH_FACTORS = (1 / 6, 1 / 2, 1)
MATTE_COLOR = "#e9ccb0"

Size = tuple[int, int]
Offset = tuple[int, int]
Box = tuple[int, int, int, int]
Layers = tuple[Image.Image, ...]


def load_layers(paths: tuple[Path, Path, Path]) -> Layers:
    """Load three equally sized, single-frame PNGs in back-to-front order."""
    layers = []
    for path in paths:
        with Image.open(path, formats=("PNG",)) as image:
            if image.n_frames != 1:
                raise ValueError(f"{path} must be a single-frame PNG")
            if layers and image.size != layers[0].size:
                width, height = layers[0].size
                raise ValueError(f"{path} must match the background size of {width}x{height}")
            layers.append(image.convert("RGBA"))
    return tuple(layers)


def frame_offsets(frame_index: int, size: Size) -> tuple[Offset, ...]:
    """Return the back, middle, and front offsets at one sample of the loop."""
    width, height = size
    phase = math.tau * (frame_index % FRAME_COUNT) / FRAME_COUNT
    horizontal = width / 20 * math.sin(phase)
    vertical = height / 60 * (math.cos(phase) - 1)
    return tuple(
        (round(horizontal * depth), round(vertical * depth))
        for depth in DEPTH_FACTORS
    )


def viewport_box(size: Size) -> Box:
    """Reserve enough artwork outside the centered viewport for every offset."""
    width, height = size
    margin_x = round(width / 18)
    margin_y = round(height / 12)
    return margin_x, margin_y, width - margin_x, height - margin_y


def render_frame(layers: Layers, frame_index: int) -> Image.Image:
    """Composite the translated RGBA layers into one opaque viewport."""
    size = layers[0].size
    left, top, right, bottom = viewport_box(size)
    frame = Image.new("RGBA", (right - left, bottom - top), MATTE_COLOR)
    for layer, (dx, dy) in zip(layers, frame_offsets(frame_index, size), strict=True):
        # Sample the layer in the opposite direction of its on-screen movement.
        source = (left - dx, top - dy, right - dx, bottom - dy)
        frame.alpha_composite(layer.crop(source))
    return frame.convert("RGB")
