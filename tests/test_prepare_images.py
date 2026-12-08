from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from tools.prepare_images import apply_crop, crop_geometry, verify_pixels


def regular_page(height, footer_offset, left_header=(108, 298), right_legend_shift=0):
    rgb = np.full((height, 1000, 3), 255, dtype=np.uint8)
    green = (0, 145, 44)
    rgb[:2, left_header[0]:left_header[1]] = green
    rgb[:2, 702:892] = green
    rgb[footer_offset, 27:458] = green
    rgb[footer_offset, 542:973 + right_legend_shift] = green
    for left in (27, 456, 542, 971 + right_legend_shift):
        rgb[height + footer_offset + 1:height - 1, left:left + 2] = green
    return rgb


class ImagePreparationTests(unittest.TestCase):
    def test_openings_use_a_rectangular_crop(self):
        rgb = np.zeros((1531, 1000, 3), dtype=np.uint8)
        for number in (1, 2):
            box, holes, _ = crop_geometry(number, rgb)
            self.assertEqual(box, (184, 181, 817, 1349))
            self.assertEqual(holes, [])
            self.assertEqual(apply_crop(rgb, box, holes).size, (633, 1168))

    def test_taller_page_retains_extended_headers_and_footer(self):
        rgb = regular_page(1533, -75, (108, 578))
        box, holes, _ = crop_geometry(426, rgb)
        rgba = np.asarray(apply_crop(rgb, box, holes))
        self.assertEqual(rgba.shape, (1533, 953, 4))
        self.assertEqual(rgba[24, 570 - 24, 3], 255)
        self.assertEqual(rgba[24, 580 - 24, 3], 0)
        self.assertEqual(rgba[24, 705 - 24, 3], 255)
        self.assertEqual(rgba[-69, 92 - 24, 3], 255)
        self.assertEqual(rgba[-69, 500 - 24, 3], 0)
        self.assertEqual(rgba[-22, 500 - 24, 3], 255)

    def test_right_note_is_kept_up_to_the_native_edge(self):
        rgb = regular_page(1531, -75)
        rgb[231:304, 980:] = (42, 0, 67)
        box, holes, _ = crop_geometry(77, rgb)
        rgba = np.asarray(apply_crop(rgb, box, holes))
        self.assertEqual(box, (24, 0, 1000, 1531))
        np.testing.assert_array_equal(rgba[231:304, -20:, :3], rgb[231:304, 980:])
        self.assertTrue((rgba[231:304, -20:, 3] == 255).all())
        self.assertEqual(rgba[226, -1, 3], 0)
        self.assertEqual(rgba[307, -1, 3], 0)

    def test_unexpected_footer_position_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Footer rule"):
            crop_geometry(3, regular_page(1531, -75))

    def test_right_legend_rule_and_its_faint_edge_survive_the_crop(self):
        rgb = regular_page(1531, -75, right_legend_shift=2)
        rgb[-42:-2, 975] = (193, 230, 219)
        box, holes, geometry = crop_geometry(70, rgb)
        rgba = np.asarray(apply_crop(rgb, box, holes))
        self.assertEqual(geometry["footer_legend_bounds_x"][-1], 977)
        np.testing.assert_array_equal(rgba[-42:-2, 973 - 24:976 - 24, :3], rgb[-42:-2, 973:976])
        self.assertTrue((rgba[-42:-2, 973 - 24:976 - 24, 3] == 255).all())
        self.assertEqual(rgba[200, 974 - 24, 3], 0)

    def test_unidentified_fragment_is_preserved_instead_of_cut(self):
        rgb = regular_page(1531, -75)
        rgb[5:13, 993:] = (42, 42, 42)
        box, holes, _ = crop_geometry(565, rgb)
        rgba = np.asarray(apply_crop(rgb, box, holes))
        self.assertEqual(box, (24, 0, 1000, 1531))
        np.testing.assert_array_equal(rgba[5:13, -7:, :3], rgb[5:13, 993:])
        self.assertTrue((rgba[5:13, -7:, 3] == 255).all())
        self.assertEqual(rgba[16, 985 - 24, 3], 0)
        self.assertEqual(rgba[17, -1, 3], 0)

    def test_png_verification_rejects_a_changed_pixel_or_mask(self):
        rgb = np.arange(60, dtype=np.uint8).reshape((4, 5, 3))
        box = (1, 1, 5, 4)
        holes = [(2, 1, 3, 2)]
        with TemporaryDirectory() as directory:
            path = Path(directory) / "page.png"
            cropped = apply_crop(rgb, box, holes)
            cropped.save(path)
            keep, _ = verify_pixels(rgb, box, holes, path)
            self.assertEqual(int(keep.sum()), 11)
            cropped.putpixel((0, 0), (0, 0, 0, 255))
            cropped.save(path)
            with self.assertRaisesRegex(ValueError, "retained RGB pixel"):
                verify_pixels(rgb, box, holes, path)
            cropped = apply_crop(rgb, box, holes)
            cropped.putpixel((1, 0), (0, 0, 0, 255))
            cropped.save(path)
            with self.assertRaisesRegex(ValueError, "transparent pixels"):
                verify_pixels(rgb, box, holes, path)


if __name__ == "__main__":
    unittest.main()
