import importlib.util
import unittest

if importlib.util.find_spec("cv2") is None:
    raise unittest.SkipTest("Install the ayah-markers dependency group to run boundary tests")

import numpy as np

from tools.ayah_page_continuation import (
    after_marker, before_marker, fragments, geometry_status, key, lexical_witness,
    region_support, resolve, signals, visual_mask,
)


class ReadingRegionTests(unittest.TestCase):
    def test_tail_zones_follow_arabic_reading_direction(self):
        image = np.full((200, 300), 255, dtype=np.uint8)
        marker = {"center_prepared": [75, 115], "box_prepared": [50, 80, 100, 150]}
        self.assertEqual(((0, 78, 48, 165), (0, 165, 300, 200)), after_marker(image, marker))
        self.assertEqual(((0, 0, 300, 65), (102, 65, 300, 152)), before_marker(image, marker))

    def test_header_and_both_marker_types_are_excluded_from_text_support(self):
        image = np.zeros((200, 300), dtype=np.uint8)
        page = {
            "header_bands_prepared_y": [[40, 60]],
            "markers": [{"box_prepared": [10, 100, 30, 120], "status": "numbered"},
                        {"box_prepared": [55, 134, 80, 160], "status": "empty"}],
        }
        detached = visual_mask(image, page)
        self.assertTrue(np.all(detached[40:60] == 255))
        self.assertTrue(np.all(detached[100:120, 10:30] == 255))
        self.assertTrue(np.all(detached[134:160, 55:80] == 255))
        self.assertTrue(np.all(detached[100:120, 80:150] == 0))
        self.assertTrue(np.all(image == 0))

    def test_a_thin_residue_requires_review_but_is_not_a_positive(self):
        gray = np.full((25, 50), 255, dtype=np.uint8)
        gray[0:2, 0:18] = 170
        tail = signals([region_support(gray, (0, 0, 50, 25))])
        self.assertEqual({"components": False, "projection": False, "weak_residue": True}, tail)
        self.assertEqual("needs_geometry_review", geometry_status(tail, {"projection": True}))

    def test_blank_tail_and_coherent_text_are_distinguished(self):
        gray = np.full((30, 50), 255, dtype=np.uint8)
        clean = signals([region_support(gray, (0, 0, 50, 30))])
        gray[6:20, 5:18] = 90
        text = signals([region_support(gray, (0, 0, 50, 30))])
        self.assertEqual("no_continuation", geometry_status(clean, text))
        self.assertEqual("continuation_candidate", geometry_status(text, text))
        self.assertEqual("needs_geometry_review", geometry_status(text, clean))


class SourceFragmentTests(unittest.TestCase):
    def setUp(self):
        self.text = "۞\u00a0هَذَا كِتَابٌ  فِي بَيْتٍ\u00a0\ufc00"
        self.ayah = {"id": 1, "sura_no": 1, "aya_no": 1, "aya_text": self.text}

    def test_witness_returns_original_code_point_offset(self):
        offset = lexical_witness(self.text, "هذا كتاب", "في بيت")
        self.assertEqual(self.text.index("فِي"), offset)
        result = fragments(self.ayah, 10, offset)
        self.assertEqual((offset - 2, offset), result["separator_span_unicode"])
        self.assertEqual(["U+0020", "U+0020"], result["separator_codepoints"])
        self.assertEqual([10, 11], [part["page"] for part in result["fragments"]])
        rebuilt = "".join(part["text"] for part in result["fragments"])
        self.assertEqual(self.text.encode("utf-8"), rebuilt.encode("utf-8"))
        self.assertTrue(result["fragments"][1]["text"].endswith("\u00a0\ufc00"))
        self.assertEqual({"encoded_verse_end", "rub_al_hizb_sign"},
                         {item["role"] for item in result["editorial_units"]})

    def test_matching_view_keeps_article_letters_without_editing_source(self):
        self.assertEqual("الله", key("اَ۬للَّهُ"))
        self.assertEqual("في", key("فِے"))
        self.assertEqual("كتب", key("كُتُبٌ\u00a0\ufc00"))

    def test_unmatched_and_ambiguous_witnesses_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "match 0"):
            lexical_witness(self.text, "هذا كتاب", "ذلك باب")
        with self.assertRaisesRegex(ValueError, "match 2"):
            lexical_witness("هذا كتاب في بيت ثم هذا كتاب في بيت", "هذا كتاب", "في بيت")

    def test_low_evidence_preserves_pending_state(self):
        record = {"pages": [10, 11], "geometry": "continuation_candidate"}
        self.assertEqual("unresolved", resolve(record, self.ayah, None, {})["status"])
        witness = {"kind": "continuation", "corpus_id": 1,
                   "left_phrase": "هذا كتاب", "right_phrase": "في بيت"}
        self.assertEqual("visual_lexical_witness", resolve(record, self.ayah, witness, {})["resolution"])


if __name__ == "__main__":
    unittest.main()
