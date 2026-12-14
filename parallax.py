"""Render three depth layers along a looping camera path."""

import argparse
import math
from pathlib import Path
from tempfile import NamedTemporaryFile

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


def animation_palette(layers: Layers) -> Image.Image:
    """Build a shared GIF palette from six evenly spaced views."""
    sample_count = 6
    samples = []
    for frame_index in range(0, FRAME_COUNT, FRAME_COUNT // sample_count):
        sample = render_frame(layers, frame_index)
        sample.thumbnail((320, 160), Image.Resampling.BOX)
        samples.append(sample)

    width, height = samples[0].size
    swatches = Image.new("RGB", (width, height * len(samples)))
    for index, sample in enumerate(samples):
        swatches.paste(sample, (0, index * height))
    return swatches.quantize(colors=256)


def write_gif(layers: Layers, output: Path) -> None:
    """Write a complete GIF before replacing the destination file."""
    palette = animation_palette(layers)
    frames = (
        render_frame(layers, frame_index).quantize(palette=palette, dither=Image.Dither.NONE)
        for frame_index in range(FRAME_COUNT)
    )
    first_frame = next(frames)

    temporary_path = None
    try:
        with NamedTemporaryFile(dir=output.parent, suffix=".gif", delete=False) as temporary:
            temporary_path = Path(temporary.name)
            first_frame.save(
                temporary,
                format="GIF",
                save_all=True,
                append_images=frames,
                duration=FRAME_DURATION_MS,
                loop=0,
                disposal=1,
                palette=palette.palette,
                optimize=False,
            )
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Make a three-second parallax GIF from three PNGs.")
    parser.add_argument("background", type=Path, help="farthest layer PNG")
    parser.add_argument("midground", type=Path, help="middle layer PNG")
    parser.add_argument("foreground", type=Path, help="nearest layer PNG")
    parser.add_argument("-o", "--output", type=Path, default=Path("postcard.gif"), help="GIF output path")
    args = parser.parse_args()

    sources = (args.background, args.midground, args.foreground)
    try:
        destination = args.output.resolve()
        if any(destination == source.resolve() for source in sources):
            raise ValueError("the output path must differ from all three input paths")
        layers = load_layers(sources)
        write_gif(layers, args.output)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        parser.error(str(error))

    left, top, right, bottom = viewport_box(layers[0].size)
    print(f"Wrote {args.output} ({right - left}x{bottom - top}, 3 seconds per loop)")


if __name__ == "__main__":
    main()
