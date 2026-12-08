import unittest

import numpy as np

from tools.color_palette import BACKGROUND, EDITORIAL, UNKNOWN, Palette, text_area


class ColorPaletteTests(unittest.TestCase):
    def setUp(self):
        self.palette = Palette()

    def test_representative_colors_resolve_to_their_stable_ids(self):
        actual = self.palette.classify_rgb(self.palette.rgb)
        np.testing.assert_array_equal(actual, range(len(self.palette.ids)))

    def test_close_pinks_abstain_when_separation_is_insufficient(self):
        pixels = np.array([[198, 0, 106], [248, 253, 250], [235, 255, 255]], dtype=np.uint8)
        np.testing.assert_array_equal(self.palette.classify_rgb(pixels), [UNKNOWN, BACKGROUND, UNKNOWN])

    def test_gray_pixels_on_a_transition_abstain(self):
        image = np.full((7, 7, 3), 255, dtype=np.uint8)
        image[1:6, 1:6] = 159
        image[:, 0] = 4
        found = self.palette.classify_image(image, np.ones((7, 7), dtype=bool))
        self.assertEqual(self.palette.ids[found[3, 3]], "gray")
        self.assertEqual(found[3, 1], UNKNOWN)

    def test_editorial_mask_overrules_a_matching_green(self):
        green = self.palette.rgb[self.palette.ids.index("green")]
        image = np.tile(green, (10, 10, 1))
        body = np.ones((10, 10), dtype=bool)
        body[:4] = False
        found = self.palette.classify_image(image, body)
        self.assertEqual(found[2, 5], EDITORIAL)
        self.assertEqual(self.palette.ids[found[6, 5]], "green")

    def test_geometry_excludes_headers_and_all_editorial_box_types(self):
        page = {
            "editorial": {"sura_headers": [{"band_prepared_y": [3, 6]}],
                          "empty_ornaments": [{"box_prepared": [3, 25, 7, 29]}],
                          "opening_basmalas": [{"box_prepared": [21, 22, 26, 26]}]},
            "fragments": [{"numbered_marker": {"box_prepared": [35, 18, 40, 23]}}],
        }
        mask = text_area((45, 50, 3), page)
        for y, x in ((0, 48), (26, 3), (25, 22), (18, 35)):
            self.assertFalse(mask[y, x])
        self.assertTrue(mask[41, 47])
