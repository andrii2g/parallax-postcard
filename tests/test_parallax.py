import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw, ImageSequence

import parallax


SCRIPT = Path(parallax.__file__).resolve()
SCENE_SIZE = (720, 480)
FIXTURE_SIZE = (144, 96)
SKY = (25, 60, 110)
HEADLAND = (210, 90, 36)
GRASS = (22, 170, 96)


class CameraTests(unittest.TestCase):
    def test_bundled_scene_has_three_distinct_displacement_ranges(self):
        frames = [
            parallax.frame_offsets(frame, SCENE_SIZE)
            for frame in range(parallax.FRAME_COUNT)
        ]

        for offsets, limits in zip(zip(*frames), ((6, 3), (18, 8), (36, 16))):
            horizontal, vertical = zip(*offsets)
            width, depth = limits
            self.assertEqual((min(horizontal), max(horizontal)), (-width, width))
            self.assertEqual((min(vertical), max(vertical)), (-depth, 0))

    def test_wrap_continues_the_same_motion_through_the_starting_pose(self):
        start = parallax.frame_offsets(0, SCENE_SIZE)
        first_step = parallax.frame_offsets(1, SCENE_SIZE)
        last = parallax.frame_offsets(parallax.FRAME_COUNT - 1, SCENE_SIZE)

        self.assertEqual(start, ((0, 0), (0, 0), (0, 0)))
        self.assertEqual(parallax.frame_offsets(parallax.FRAME_COUNT, SCENE_SIZE), start)
        for (last_x, last_y), (first_x, first_y) in zip(last, first_step):
            self.assertLess(last_x, 0)
            self.assertEqual(last_x, -first_x)
            self.assertEqual(last_y, first_y)

    def test_bundled_scene_viewport_has_room_for_the_largest_translation(self):
        self.assertEqual(parallax.viewport_box(SCENE_SIZE), (40, 40, 680, 440))


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.background = self.folder / "background.png"
        self.middle = self.folder / "middle.png"
        self.foreground = self.folder / "foreground.png"
        self.output = self.folder / "postcard.gif"

        Image.new("RGBA", FIXTURE_SIZE, (*SKY, 255)).save(self.background)
        Image.new("RGBA", FIXTURE_SIZE).save(self.middle)
        Image.new("RGBA", FIXTURE_SIZE).save(self.foreground)

    def run_cli(self, *, output=None):
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                self.background.name,
                self.middle.name,
                self.foreground.name,
                "--output",
                (output or self.output).name,
            ],
            cwd=self.folder,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def test_export_composites_alpha_in_order_and_moves_the_foreground(self):
        middle = Image.new("RGBA", FIXTURE_SIZE)
        ImageDraw.Draw(middle).rectangle((42, 22, 109, 73), fill=(*HEADLAND, 255))
        middle.save(self.middle)

        foreground = Image.new("RGBA", FIXTURE_SIZE)
        draw = ImageDraw.Draw(foreground)
        draw.rectangle((66, 34, 83, 61), fill=(*GRASS, 255))
        draw.rectangle((86, 34, 96, 61), fill=(*GRASS, 128))
        foreground.save(self.foreground)

        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)

        left, top, right, bottom = parallax.viewport_box(FIXTURE_SIZE)
        with Image.open(self.output) as gif:
            self.assertEqual(gif.format, "GIF")
            self.assertEqual(gif.size, (right - left, bottom - top))
            self.assertEqual(gif.info["loop"], 0)

            initial = gif.convert("RGB")
            self.assertEqual(initial.getpixel((20 - left, 45 - top)), SKY)
            self.assertEqual(initial.getpixel((54 - left, 45 - top)), HEADLAND)
            self.assertEqual(initial.getpixel((67 - left, 45 - top)), GRASS)
            self.assertEqual(initial.getpixel((90 - left, 45 - top)), (116, 130, 66))

            elapsed = 0
            quarter = None
            for frame in ImageSequence.Iterator(gif):
                end = elapsed + frame.info["duration"]
                if elapsed <= 750 < end:
                    quarter = frame.convert("RGB")
                elapsed = end

            self.assertEqual(elapsed, 3000)
            self.assertIsNotNone(quarter)
            self.assertEqual(quarter.getpixel((67 - left, 45 - top)), HEADLAND)

    def test_identical_composites_still_export_a_three_second_loop(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)

        with Image.open(self.output) as gif:
            self.assertEqual(gif.info["loop"], 0)
            self.assertEqual(
                sum(frame.info["duration"] for frame in ImageSequence.Iterator(gif)),
                3000,
            )

    def test_rejects_layers_with_different_sizes(self):
        Image.new("RGBA", (143, 96)).save(self.middle)
        self.assert_rejected()

    def test_rejects_non_png_content_with_a_png_extension(self):
        Image.new("RGB", FIXTURE_SIZE).save(self.foreground, format="BMP")
        self.assert_rejected()

    def test_rejects_an_output_path_that_would_replace_an_input(self):
        original = self.background.read_bytes()
        result = self.run_cli(output=self.background)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("output path", result.stderr)
        self.assertEqual(self.background.read_bytes(), original)

    def assert_rejected(self):
        result = self.run_cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr.strip())
        self.assertFalse(self.output.exists())
