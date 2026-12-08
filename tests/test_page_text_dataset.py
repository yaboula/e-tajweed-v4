import importlib.util
import unittest

if importlib.util.find_spec("cv2") is None:
    raise unittest.SkipTest("Install the ayah-markers dependency group to run page dataset tests")

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from tools.page_text_dataset import (
    SCHEMA_PATH, Sources, expected_locations, fragment, json_bytes, make_pages,
    original_page_audit, read_json,
)


def row(number, text, legacy_page="1"):
    return {"id": number, "sura_no": 1, "aya_no": number, "aya_text": text, "page": legacy_page}


def marker(page, number, value=None, status="numbered"):
    return {"id": f"p{page:03}-{number:02}", "status": status, "visual_number": value,
            "box_prepared": [2, 4, 10, 14], "box_native": [32, 52, 40, 62]}


def image_metadata(page):
    return {"pdf_page": page + 2, "prepared_sha256": "a" * 64, "prepared_size": [940, 1404],
            "native_size": [1000, 1531], "crop_box": [30, 48, 970, 1452]}


def scenario():
    return Sources(
        manifest={n: image_metadata(n) for n in (1, 2, 3)},
        recognition=[
            {"page": 1, "markers": [marker(1, 1, 1)]},
            {"page": 2, "markers": [marker(2, 1, 2), marker(2, 2, status="empty")]},
            {"page": 3, "markers": [marker(3, 1, 3)]},
        ],
        corpus={
            1: row(1, "نَصٌّ\u00a0\ufc00", "1"),
            2: row(2, "أَ  بَ\u00a0\ufc01", "1-2"),
            3: row(3, "۞\u00a0تَ  ثَ\u00a0\ufc02", "1"),
        },
        cuts={2: (1, 2, 4), 3: (2, 3, 6)},
        headers={1: [{"sura": 1, "band_prepared_y": [12, 118]}], 2: [], 3: []},
    )


class TextDatasetTests(unittest.TestCase):
    def test_incoming_and_outgoing_fragments_share_a_page_in_reading_order(self):
        source = scenario()
        pages = list(make_pages(source))
        self.assertEqual([(2, "final"), (3, "initial")],
                         [(f["id"], f["kind"]) for f in pages[1]["fragments"]])
        self.assertEqual("p002-01", pages[1]["fragments"][0]["numbered_marker"]["id"])
        self.assertIsNone(pages[1]["fragments"][1]["numbered_marker"])
        self.assertEqual("p002-02", pages[1]["editorial"]["empty_ornaments"][0]["id"])
        self.assertEqual([6, 10], pages[2]["fragments"][0]["span_unicode"])
        expected = expected_locations(source)
        self.assertEqual([(2, "final", [4, 8]), (3, "initial", [0, 6])],
                         [place[:3] for place in expected[2]])

    def test_fragment_preserves_exact_source_bytes_and_absolute_sign_offsets(self):
        value = row(1, "۞\u00a0بَ  سَ\u00a0\ufc00")
        initial = fragment(value, "initial", 0, 6, None)
        final = fragment(value, "final", 6, len(value["aya_text"]), marker(2, 1, 1))
        self.assertTrue(initial["text"].endswith("  "))
        self.assertEqual((initial["text"] + final["text"]).encode(), value["aya_text"].encode())
        self.assertEqual([0, 1], initial["encoded_signs"][0]["span_unicode"])
        self.assertEqual([9, 10], final["encoded_signs"][0]["span_unicode"])

    def test_legacy_pages_are_used_only_in_the_difference_report(self):
        source = scenario()
        before = list(make_pages(source))
        source.corpus[2]["page"] = "47"
        self.assertEqual(before, list(make_pages(source)))
        observed = {1: [(1, [], "")], 2: [(1, [], ""), (2, [], "")], 3: [(2, [], ""), (3, [], "")]}
        comparison = original_page_audit(source, observed)
        self.assertEqual(2, comparison["affected_ayahs"])
        self.assertEqual([1, 2, 3, 47], comparison["affected_pages"])
        self.assertEqual([1, 2], comparison["differences"][0]["master_pages"])

    def test_schema_accepts_generated_pages_and_rejects_text_coordinates(self):
        validator = Draft202012Validator(read_json(SCHEMA_PATH))
        pages = list(make_pages(scenario()))
        for page in pages:
            validator.validate(page)
        pages[0]["fragments"][0]["word_boxes"] = [[2, 4, 10, 14]]
        with self.assertRaises(ValidationError):
            validator.validate(pages[0])

    def test_initial_fragment_cannot_claim_a_numbered_marker(self):
        validator = Draft202012Validator(read_json(SCHEMA_PATH))
        page = next(make_pages(scenario()))
        page["fragments"][-1]["numbered_marker"] = page["fragments"][0]["numbered_marker"]
        with self.assertRaises(ValidationError):
            validator.validate(page)

    def test_canonical_json_preserves_nonbreaking_space_and_uses_lf(self):
        raw = json_bytes({"text": "ا\u00a0\ufc00"})
        self.assertNotIn(b"\r\n", raw)
        self.assertTrue(raw.endswith(b"\n"))
        self.assertIn(b"\xc2\xa0", raw)

    def test_independent_proof_rejects_wrong_visual_number(self):
        source = scenario()
        source.recognition[0]["markers"][0]["visual_number"] = 4
        with self.assertRaisesRegex(ValueError, "does not correspond to ayah 1"):
            expected_locations(source)


if __name__ == "__main__":
    unittest.main()
