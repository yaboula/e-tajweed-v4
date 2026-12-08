import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if importlib.util.find_spec("cv2") is None:
    raise unittest.SkipTest("Install the ayah-markers dependency group to run detector tests")

import cv2 as cv
import numpy as np

from tools.audit_ayah_markers import match_annotations, verify
from tools.ayah_markers import (
    Candidate, EXEMPLARS, MANIFEST_SHA256, PREPARED, TemplateBank, detect_page,
    load_manifest, masked_template, native_box, read_gray, suppress,
)


class MarkerTests(unittest.TestCase):
    def test_mask_excludes_center_but_retains_rim(self):
        image = np.full((74, 58), 255, dtype=np.uint8)
        inks, mask = masked_template(image, 58, 74)
        self.assertEqual(0, mask[37, 29])
        self.assertEqual(0, mask[0, 0])
        self.assertEqual(1, mask[0, 29])
        self.assertEqual(1, mask[37, 4])
        self.assertEqual(0, inks.max())

    def test_suppression_keeps_best_neighbor_and_close_distinct_markers(self):
        best = Candidate((20, 20, 78, 94), .91, "outline")
        repeated = Candidate((22, 21, 79, 95), .78, "lower_filled")
        separate = Candidate((82, 20, 140, 94), .86, "outline")
        self.assertEqual([best, separate], suppress([repeated, separate, best], 18))

    def test_native_coordinates_include_both_crop_offsets(self):
        self.assertEqual((330, 531, 380, 594),
                         native_box((146, 350, 196, 413), (184, 181, 817, 1232)))
        self.assertEqual((35, 54, 91, 126),
                         native_box((5, 5, 61, 77), (30, 49, 970, 1452)))

    def test_annotation_comparison_reports_omission_false_positive_and_duplicate(self):
        boxes = [(8, 8, 12, 12), (9, 8, 13, 12), (88, 88, 92, 92)]
        result = match_annotations(boxes, [(10, 10), (50, 50)])
        self.assertEqual(1, result["matches"])
        self.assertEqual([1], result["missed_reference_indices"])
        self.assertEqual([1, 2], result["extra_prediction_indices"])
        self.assertEqual([1], result["duplicate_prediction_indices"])

    def test_annotation_comparison_resolves_competing_matches(self):
        boxes = [(8, 8, 12, 12), (19, 8, 23, 12)]
        result = match_annotations(boxes, [(11, 10), (9, 10), (8, 10)])
        self.assertEqual(2, result["matches"])
        self.assertEqual(1, len(result["missed_reference_indices"]))
        self.assertEqual([], result["extra_prediction_indices"])

    def test_inputs_reject_unapproved_manifest_and_image(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "manifest.json").write_text("{}", encoding="utf-8")
            (path / "001.png").write_bytes(b"modified source")
            with self.assertRaisesRegex(ValueError, "approved PREPARE-IMAGES-01"):
                load_manifest(path / "manifest.json")
            with self.assertRaisesRegex(ValueError, "approved PNG SHA-256"):
                read_gray(path, {"image": 1, "prepared_sha256": "0" * 64})

    def test_no_candidates_on_blank_page(self):
        patch = np.full((63, 50), 255, dtype=np.uint8)
        cv.ellipse(patch, (25, 31), (21, 26), 0, 0, 360, 0, 3)
        bank = TemplateBank({"gold": patch})
        page = {
            "image": 1, "pdf_page": 3, "prepared_sha256": "0" * 64,
            "prepared_size": [633, 1051], "native_size": [1000, 1531],
            "crop_box": [184, 181, 817, 1232], "layout": "opening",
        }
        record, comparison = detect_page(np.full((1051, 633), 255, dtype=np.uint8), page, bank)
        self.assertEqual(0, record["count"])
        self.assertEqual(["no_detection"], record["flags"])
        self.assertEqual([], comparison["rejected_candidates"])


@unittest.skipUnless((PREPARED / "manifest.json").exists(), "Official PNG checkpoint unavailable")
class OfficialMarkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cv.setNumThreads(1)
        cls.manifest = load_manifest(PREPARED / "manifest.json")
        cls.images = PREPARED / "prepared"
        cls.bank = TemplateBank({
            style: read_gray(cls.images, cls.manifest[number])[y0:y1, x0:x1]
            for style, (number, (x0, y0, x1, y1)) in EXEMPLARS.items()
        })

    def page(self, number):
        entry = self.manifest[number]
        return detect_page(read_gray(self.images, entry), entry, self.bank)

    def test_openings_and_normal_page_have_verified_coordinates(self):
        pages = [self.page(number)[0] for number in (1, 2, 602)]
        self.assertEqual([7, 4, 14], [page["count"] for page in pages])
        result = {
            "prepared_manifest_sha256": MANIFEST_SHA256,
            "pages": pages, "page_count": 3, "marker_count": 25,
        }
        self.assertEqual([], verify(result, self.manifest)["duplicate_pairs"])

    def test_small_light_interior_is_detected(self):
        page, comparison = self.page(113)
        blank = next(marker for marker in page["markers"] if "light_interior" in marker["flags"])
        self.assertEqual((721, 309, 759, 358), blank["box_prepared"])
        self.assertEqual((751, 357, 789, 406), blank["box_native"])
        self.assertIn("small_ornament", blank["flags"])
        self.assertEqual(5, len(comparison["baseline_template_boxes"]))
        self.assertEqual(6, page["count"])

    def test_contour_only_calligraphy_in_ruled_boxes_is_rejected(self):
        for number, center_point in ((568, (374, 822)), (590, (387, 62))):
            with self.subTest(page=number):
                page, comparison = self.page(number)
                self.assertEqual(0, match_annotations(
                    [m["box_prepared"] for m in page["markers"]], [center_point]
                )["matches"])
                self.assertEqual(1, match_annotations(
                    comparison["contour_boxes"], [center_point]
                )["matches"])


if __name__ == "__main__":
    unittest.main()
