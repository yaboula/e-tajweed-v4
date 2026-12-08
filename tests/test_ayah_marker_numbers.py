import importlib.util
import json
import unittest

if importlib.util.find_spec("cv2") is None:
    raise unittest.SkipTest("Install the ayah-markers dependency group to run recognition tests")

import cv2 as cv
import numpy as np

from tools.audit_ayah_marker_numbers import audit_section, audit_sequence, group_visual_sections
from tools.ayah_marker_numbers import (
    CALIBRATION, DETECTIONS_PATH, DigitTemplates, Reading, header_bands, load_detections, process_page,
    read_number_source, reading_rows, select_reading,
)
from tools.ayah_markers import PREPARED, load_manifest


def guess(number, score=0.95, margin=0.10):
    return Reading(number, score, margin, 132, ())


def marker(identifier, x, y, value=None, status="numbered"):
    return {"id": identifier, "center_prepared": [x, y], "visual_number": value, "status": status}


class ReadingTests(unittest.TestCase):
    def test_strong_graphical_projection_recovers_a_digit_touching_the_rim(self):
        complete, incomplete = guess(185), guess(85, .98)
        self.assertEqual((complete, "projection_only"), select_reading(complete, incomplete))

    def test_weak_projection_uses_supported_components_or_abstains(self):
        projected = guess(223, .75)
        components = guess(23)
        self.assertEqual((components, "components_only"), select_reading(projected, components))
        self.assertEqual((None, "undecidable"), select_reading(projected, guess(23, .90, .02)))

    def test_visual_rows_sort_right_to_left_independently_of_geometric_id(self):
        left, right = marker("a", 30, 80), marker("b", 830, 85)
        next_line = marker("c", 750, 173)
        self.assertEqual([[right, left], [next_line]], reading_rows([left, next_line, right]))

    def test_green_headers_require_a_wide_persistent_band(self):
        image = np.full((120, 300, 3), 255, dtype=np.uint8)
        image[2:4, :80] = [20, 130, 20]
        image[60:75, :80] = [20, 130, 20]
        self.assertEqual([(120, 150)], header_bands(image))

    def test_a_banner_at_the_bottom_introduces_the_section_on_the_next_page(self):
        a = marker("a", 90, 150, 1)
        b = marker("b", 90, 30, 1)
        sections, overlaps = group_visual_sections([
            {"page": 1, "header_bands_prepared_y": [[25, 100], [1000, 1100]], "markers": [a]},
            {"page": 2, "header_bands_prepared_y": [], "markers": [b]},
        ])
        self.assertEqual({1: [a], 2: [b]}, sections)
        self.assertEqual([], overlaps)

    def test_corpus_check_preserves_blank_between_two_visually_printed_numbers(self):
        markers = [marker("a", 0, 0, 1), marker("b", 0, 10, status="empty"), marker("c", 0, 20, 2)]
        checks, issues = audit_section(1, markers, [1, 2])
        self.assertEqual([], issues)
        self.assertIsNone(checks["b"]["expected_number"])
        self.assertTrue(checks["b"]["between_consecutive_numbers"])

    def test_corpus_check_reports_a_mismatch_without_changing_visual_value(self):
        a, b = marker("a", 0, 0, 1), marker("b", 0, 10, 7)
        checks, issues = audit_section(1, [a, b], [1, 2])
        self.assertEqual(("mismatch", 2), (checks["b"]["check"], checks["b"]["expected_number"]))
        self.assertEqual(7, b["visual_number"])
        self.assertEqual([{"section": 1, "kind": "mismatch", "id": "b",
                           "visual_number": 7, "expected_number": 2}], issues)

    def test_corpus_check_reports_duplicate_and_missing_value_independently(self):
        a, b, c = marker("a", 0, 0, 1), marker("b", 0, 10, 1), marker("c", 0, 20, 3)
        _, issues = audit_section(1, [a, b, c], [1, 2, 3])
        self.assertIn("duplicate_number", [issue["kind"] for issue in issues])
        _, missing = audit_section(1, [a, c], [1, 2, 3])
        self.assertEqual([2], missing[0]["expected_numbers"])

    def test_single_page_context_only_checks_local_progression(self):
        document = {"pages": [{"page": 113, "header_bands_prepared_y": [],
                    "markers": [marker("a", 0, 0, 33), marker("b", 0, 10, 35)]}]}
        result = audit_sequence(document, {1: [1, 2]})
        self.assertEqual("incomplete_page_scope", result["status"])
        self.assertEqual("local_anchor", result["checks"]["a"]["check"])
        self.assertEqual("local_jump", result["checks"]["b"]["check"])
        self.assertEqual(34, result["checks"]["b"]["local_expected_number"])


@unittest.skipUnless(DETECTIONS_PATH.exists(), "Accepted detections and official PNGs unavailable")
class OfficialReadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cv.setNumThreads(1)
        cls.manifest = load_manifest(PREPARED / "manifest.json")
        cls.detections = load_detections(DETECTIONS_PATH, cls.manifest)
        cls.images = PREPARED / "prepared"
        cls.templates = DigitTemplates.from_pages(
            json.loads(CALIBRATION.read_bytes()), cls.images, cls.detections, cls.manifest
        )

    def read(self, number):
        gray, headers = read_number_source(self.images, self.manifest[number])
        return process_page(self.detections[number], gray, self.templates, headers)

    def test_real_empty_ornament_preserves_id_and_geometry(self):
        page = self.read(113)
        marker = next(m for m in page["markers"] if m["id"] == "p113-01")
        self.assertEqual("empty", marker["status"])
        self.assertIsNone(marker["visual_number"])
        self.assertEqual([751, 357, 789, 406], marker["box_native"])

    def test_real_joined_and_clipped_digits_use_visual_alternatives(self):
        for page_no, identifier, printed, method in (
            (53, "p053-06", 28, "projection_only"),
            (130, "p130-04", 23, "components_only"),
            (450, "p450-15", 117, "projection_only"),
        ):
            with self.subTest(page=page_no):
                marker = next(m for m in self.read(page_no)["markers"] if m["id"] == identifier)
                self.assertEqual((printed, method), (marker["visual_number"], marker["certainty"]))


if __name__ == "__main__":
    unittest.main()
