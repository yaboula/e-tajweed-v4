import importlib.util
import unicodedata
import unittest

from jsonschema import Draft202012Validator

from tools.page_text_contract import correspondence_spans, printed_ayah_number

if importlib.util.find_spec("cv2") is None:
    raise unittest.SkipTest("Install the ayah-markers dependency group to run page dataset tests")

import cv2 as cv
import numpy as np

from test_page_text_dataset import scenario
from tools.ayah_markers import TemplateBank
from tools.page_text_dataset import fragment, read_json
from tools.page_text_dataset_v2 import SCHEMA_PATH, make_pages
from tools.page_text_pixels import check_marker_pixels


class PageTextV2Tests(unittest.TestCase):
    def test_basmala_is_a_separate_region_and_uses_its_own_page(self):
        basmala = {"id": "basmala-s001", "sura": 1, "header_page": 1,
                   "box_prepared": [16, 20, 220, 70], "box_native": [46, 68, 250, 118]}
        source = scenario()
        pages = list(make_pages(source, {2: [basmala]}))
        validator = Draft202012Validator(read_json(SCHEMA_PATH))
        for page in pages:
            validator.validate(page)
        self.assertEqual(pages[0]["editorial"]["opening_basmalas"], [])
        self.assertEqual(pages[1]["editorial"]["opening_basmalas"], [basmala])
        self.assertEqual(pages[0]["fragments"][0]["text"], source.corpus[1]["aya_text"])

    def test_contract_uses_original_coordinates_across_split(self):
        word = "أَ  بَ\u200f\u00a0\ufc01"
        value = {"id": 8, "sura_no": 1, "aya_no": 2, "aya_text": word}
        first = fragment(value, "initial", 0, 4, None)
        last = fragment(value, "final", 4, len(word), {"id": "p002-01", "box_prepared": [0]*4, "box_native": [0]*4})
        self.assertEqual(correspondence_spans(first, word), ((0, 4),))
        self.assertEqual(correspondence_spans(last, word), ((4, len(word) - 1),))
        self.assertIsNone(printed_ayah_number(first))
        self.assertEqual(printed_ayah_number(last), 2)
        self.assertEqual(first["text"] + last["text"], word)
        last["text"] = unicodedata.normalize("NFKC", last["text"])
        with self.assertRaisesRegex(ValueError, "unnormalized source interval"):
            correspondence_spans(last, word)

    def test_contract_rejects_moved_terminal_interval(self):
        source = scenario()
        current = next(make_pages(source, {}))["fragments"][0]
        current["encoded_signs"][-1]["span_unicode"] = [0, 1]
        with self.assertRaisesRegex(ValueError, "Invalid legacy terminal"):
            correspondence_spans(current, source.corpus[1]["aya_text"])

    def test_blank_displacement_rejected_by_shape_before_consulting_digits(self):
        patch = np.full((65, 50), 255, dtype=np.uint8)
        cv.ellipse(patch, (25, 32), (22, 30), 0, 0, 360, 0, 3)
        gray = np.full((120, 250), 255, dtype=np.uint8)
        gray[20:85, 10:60] = patch
        bank = TemplateBank({"gold": patch})
        original = {"id": "p001-01", "box_prepared": [10, 20, 60, 85]}
        shifted = {"id": "p001-01", "box_prepared": [100, 20, 150, 85]}
        check_marker_pixels(gray, original, None, bank, None, True)
        with self.assertRaisesRegex(ValueError, "raster does not support marker box"):
            check_marker_pixels(gray, shifted, None, bank, None, True)


if __name__ == "__main__":
    unittest.main()
