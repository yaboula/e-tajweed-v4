from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from tools.prepare_images import apply_crop, crop_geometry, process_page, sha256, verify_pixels


def regular_page(height=1531, footer_offset=-75):
    rgb = np.full((height, 1000, 3), 255, dtype=np.uint8)
    green = (0, 145, 44)
    rgb[:2, 108:298] = green
    rgb[:2, 702:892] = green
    rgb[footer_offset, 27:458] = green
    rgb[footer_offset, 542:973] = green
    return rgb


class ImagePreparationTests(unittest.TestCase):
    def test_openings_use_a_rectangular_crop(self):
        rgb = np.full((1531, 1000, 3), 255, dtype=np.uint8)
        rgb[1232:, 184:817] = (0, 145, 44)
        for number in (1, 2):
            box, _ = crop_geometry(number, rgb)
            self.assertEqual(box, (184, 181, 817, 1232))
            cropped = apply_crop(rgb, box)
            self.assertEqual(cropped.size, (633, 1051))
            self.assertEqual(cropped.mode, "RGB")
            self.assertEqual(cropped.getpixel((0, 1050)), (255, 255, 255))

    def test_regular_crop_is_shared_by_the_native_heights_and_footer_offsets(self):
        for number, height, footer_offset in [(3, 1531, -77), (4, 1531, -75), (426, 1533, -75), (583, 1531, -74)]:
            with self.subTest(page=number):
                rgb = regular_page(height, footer_offset)
                rgb[49, 80] = (40, 100, 145)
                box, _ = crop_geometry(number, rgb)
                cropped = apply_crop(rgb, box)
                self.assertEqual(box, (30, 48, 970, 1452))
                self.assertEqual(cropped.size, (940, 1404))
                self.assertEqual(cropped.getpixel((50, 1)), (40, 100, 145))

    def test_upper_overrides_exclude_the_lowest_exterior_row(self):
        rgb = regular_page()
        rgb[48, 300:700] = (150, 210, 178)
        for number in (187, 250):
            box, _ = crop_geometry(number, rgb)
            self.assertEqual(box[1], 49)
            self.assertEqual(apply_crop(rgb, box).getpixel((290, 0)), (255, 255, 255))

    def test_lower_override_keeps_the_stroke_above_the_legend_contact(self):
        rgb = regular_page()
        rgb[1455, 28:458] = (175, 229, 198)
        rgb[1455, 542:973] = (175, 229, 198)
        rgb[1452:1456, 102] = (50, 75, 58)
        box, geometry = crop_geometry(6, rgb)
        self.assertEqual(box, (30, 48, 970, 1455))
        self.assertEqual(geometry["first_visible_legend_row"], 1455)
        self.assertEqual(geometry["legend_contact"]["excluded_contact_region"][1], 1455)
        cropped = apply_crop(rgb, box)
        self.assertEqual(cropped.getpixel((72, cropped.height - 1)), (50, 75, 58))

    def test_crop_rejects_a_legend_entering_the_interior(self):
        rgb = regular_page()
        rgb[1454, 28:458] = (175, 229, 198)
        rgb[1454, 542:973] = (175, 229, 198)
        with self.assertRaisesRegex(ValueError, "Crop enters the legend"):
            crop_geometry(6, rgb)

    def test_marginal_regions_are_excluded_and_recorded(self):
        rgb = regular_page()
        rgb[231:304, 980:] = (42, 0, 67)
        rgb[5:13, 993:] = (42, 0, 67)
        for number in (77, 315, 565):
            box, geometry = crop_geometry(number, rgb)
            region = geometry["marginal_exclusion"]["native_region"]
            self.assertGreaterEqual(region[0], box[2])
            self.assertFalse((np.asarray(apply_crop(rgb, box)) == (42, 0, 67)).all(axis=2).any())

    def test_png_verification_rejects_a_changed_pixel(self):
        rgb = np.arange(60, dtype=np.uint8).reshape((4, 5, 3))
        box = (1, 1, 5, 4)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "page.png"
            cropped = apply_crop(rgb, box)
            cropped.save(path)
            np.testing.assert_array_equal(np.asarray(cropped), rgb[1:4, 1:5])
            self.assertEqual(len(verify_pixels(rgb, box, path)), 64)
            cropped.putpixel((0, 0), (0, 0, 0))
            cropped.save(path)
            with self.assertRaisesRegex(ValueError, "retained RGB pixel"):
                verify_pixels(rgb, box, path)

    def test_png_verification_rejects_alpha_and_transparency_keys(self):
        rgb = np.zeros((4, 5, 3), dtype=np.uint8)
        box = (1, 1, 5, 4)
        cropped = apply_crop(rgb, box)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "page.png"
            cropped.convert("RGBA").save(path)
            with self.assertRaisesRegex(ValueError, "Expected an RGB PNG"):
                verify_pixels(rgb, box, path)
            cropped.save(path, transparency=(0, 0, 0))
            with self.assertRaisesRegex(ValueError, "Unexpected PNG transparency"):
                verify_pixels(rgb, box, path)

    def test_preparation_and_verification_use_embedded_jpeg_without_a_mirror(self):
        source = BytesIO()
        Image.new("RGB", (6, 6), (50, 90, 130)).save(source, format="JPEG")
        jpeg = source.getvalue()
        with TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "prepared").mkdir()
            with (
                patch("tools.prepare_images.native_jpeg", return_value=(8, jpeg)),
                patch("tools.prepare_images.crop_geometry", return_value=((1, 1, 5, 5), {})),
            ):
                prepared = process_page(None, 1, output, verify=False)
                verified = process_page(None, 1, output, verify=True)
                self.assertEqual(prepared, verified)
                self.assertEqual(verified["native_sha256"], sha256(jpeg))
                self.assertFalse((output / "native").exists())
                (output / "native").mkdir()
                mirror = output / "native/001.jpg"
                mirror.write_bytes(jpeg)
                self.assertEqual(verified, process_page(None, 1, output, verify=True, check_native=True))
                mirror.write_bytes(b"incorrect")
                with self.assertRaisesRegex(ValueError, "Saved JPEG differs"):
                    process_page(None, 1, output, verify=True, check_native=True)


if __name__ == "__main__":
    unittest.main()
