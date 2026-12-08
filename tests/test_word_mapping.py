from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.line_blocks_e4 import load_approved
from tools.word_mapping import fragment_words, make_record, verify_record


def reference():
    raw = "اَ\u200dب\u00a0ت\u06deث\u00a0\ufc00"
    fragment = {"id": 26, "sura": 2, "ayah": 1, "kind": "complete", "span_unicode": [0, len(raw)],
                "text": raw, "numbered_marker": {"box_prepared": [100, 400, 110, 410]}, "encoded_signs": [
                    {"kind": "rub_al_hizb_sign", "span_unicode": [6, 7], "codepoint": "U+06DE"},
                    {"kind": "encoded_verse_end", "span_unicode": [9, 10], "codepoint": "U+FC00"},
                ]}
    return fragment, raw


def sample():
    fragment, raw = reference()
    words = fragment_words(fragment, raw)
    context = {"source": {"block_id": "003/E02"}, "words": words, "fragments": [fragment],
               "block": {"id": "003/E02", "box_prepared": [0, 100, 100, 180], "text_lines": 2, "editorial": []},
               "image": {"crop_native": [30, 48, 130, 228]}, "editorial": {"empty_ornaments": []}}
    proposal = {"block_id": "003/E02", "first_word": words[0]["id"], "last_word": words[-1]["id"], "words": [
        {"id": words[0]["id"], "row": 1, "box_block": [60, 10, 90, 20]},
        {"id": words[1]["id"], "row": 1, "box_block": [30, 10, 50, 20]},
        {"id": words[2]["id"], "row": 2, "box_block": [80, 45, 98, 65]},
    ]}
    return context, proposal


class WordMappingTests(unittest.TestCase):
    def test_exact_unicode_and_absolute_intervals(self):
        fragment, original = reference()
        words = fragment_words(fragment, original)
        self.assertEqual([w["span_unicode"] for w in words], [[0, 4], [5, 6], [7, 8]])
        self.assertEqual([w["text"] for w in words], ["اَ\u200dب", "ت", "ث"])
        self.assertEqual(fragment["text"], original)

    def test_continuation_keeps_absolute_offset_without_printed_marker(self):
        original = "سُ سَ سِ\u00a0\ufc00"
        f = {"id": 28, "sura": 2, "ayah": 1, "kind": "initial", "span_unicode": [0, 6],
             "text": original[:6], "numbered_marker": None, "encoded_signs": []}
        self.assertEqual([w["span_unicode"] for w in fragment_words(f, original)], [[0, 2], [3, 5]])
        f.update(kind="final", span_unicode=[6, 10], text=original[6:], numbered_marker={},
                 encoded_signs=[{"kind": "encoded_verse_end", "span_unicode": [9, 10], "codepoint": "U+FC00"}])
        self.assertEqual(fragment_words(f, original)[0]["span_unicode"], [6, 8])

    def test_record_rejects_repeated_or_omitted_tokens(self):
        context, proposal = sample()
        duplicate = deepcopy(proposal)
        duplicate["words"][1] = duplicate["words"][0]
        missing = deepcopy(proposal)
        del missing["words"][1]
        for invalid in (duplicate, missing):
            with self.assertRaisesRegex(ValueError, "declared interval"):
                make_record(context, invalid)

    def test_boxes_translate_and_tampered_text_or_geometry_is_rejected(self):
        context, proposal = sample()
        result = make_record(context, proposal)
        self.assertEqual(result["words"][0]["box_native"], [90, 158, 120, 168])
        self.assertEqual(verify_record(context, result)["words_per_row"], {1: 2, 2: 1})
        result["words"][0]["text"] = "اَب"
        with self.assertRaisesRegex(ValueError, "differs"):
            verify_record(context, result)
        proposal["words"][0]["box_block"][2] = 101
        with self.assertRaisesRegex(ValueError, "outside"):
            make_record(context, proposal)

    def test_rejects_vertical_inversion(self):
        context, proposal = sample()
        proposal["words"][-1]["box_block"] = [80, 1, 98, 4]
        with self.assertRaisesRegex(ValueError, "top-to-bottom"):
            make_record(context, proposal)

    def test_approved_inventory_rejects_a_modified_file(self):
        with TemporaryDirectory() as location:
            for name in ("inventario.zip", "bloques.jsonl"):
                wrong = Path(location) / name
                wrong.write_bytes(b"not approved")
                with self.assertRaisesRegex(ValueError, "SHA-256|check|hash"):
                    load_approved(wrong)
