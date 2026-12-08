import unittest

import numpy as np

from tools.line_layout import classify, layout_targets, select_cuts
from tools.line_segmentation import mask_metrics


class LineLayoutTests(unittest.TestCase):
    def test_fixed_editorial_bands_are_distinct_from_text_peaks(self):
        image = np.full((630, 400), 255, dtype=np.uint8)
        for center in (62, 155, 248, 493, 586):
            image[center-12:center+13, 30:370] = 159
        image[279:385, 8:392] = 20
        image[395:440, 100:300] = 50
        fixed = [{"kind": "header", "id": "header", "box": [0, 279, 400, 385]},
                 {"kind": "basmala", "id": "basmala", "box": [90, 390, 310, 445]}]
        targets, pitch, _, issues = layout_targets(image, fixed, [])
        self.assertAlmostEqual(pitch, 93, delta=2)
        self.assertEqual([x["kind"] for x in targets], ["text"]*3 + ["header", "basmala"] + ["text"]*2)
        self.assertEqual(issues, [])

    def test_cut_protects_marker_even_when_projection_is_blank(self):
        darkest = np.full((200, 320), 255, dtype=np.uint8)
        occupied, links = mask_metrics(darkest)
        targets = [{"kind": "text", "center": 50}, {"kind": "text", "center": 140}]
        markers = [{"id": "marker", "box": [10, 87, 30, 104]}]
        cut = select_cuts(targets, markers, 90, occupied, links)[0]
        self.assertEqual(cut["protected_boxes_crossed"], [])
        self.assertNotIn(cut["y"], range(88, 104))
        self.assertEqual(cut["projection_y"], 95)

    def test_slight_and_core_crossings_have_different_statuses(self):
        darkest = np.full((200, 320), 255, dtype=np.uint8)
        targets = [{"kind": "text", "center": 50}, {"kind": "text", "center": 140}]
        for shade, expected in ((216, "doubtful"), (154, "problematic")):
            darkest[65:125, 100:110] = shade
            cut = select_cuts(targets, [], 90, *mask_metrics(darkest))[0]
            cut["nearby_compact_components"] = []
            self.assertEqual(classify(cut)[0], expected)
            self.assertEqual(cut["contiguous_clear_margin_235"], 0)
