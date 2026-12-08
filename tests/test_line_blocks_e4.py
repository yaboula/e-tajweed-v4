from copy import deepcopy
import unittest

from tools.line_blocks import group as group_b2
from tools.line_blocks_e4 import group, optimal_ranges, verify_page
from test_line_blocks import example


def sizes(lines):
    return [sum(lines[first:last]) for first, last in optimal_ranges(lines)]


class E4BlocksTests(unittest.TestCase):
    def test_exact_four_takes_priority_over_a_balanced_remainder(self):
        self.assertEqual(sizes([3, 2, 2, 3]), [3, 4, 3])
        self.assertEqual(sizes([2, 1, 2]), [2, 3])

    def test_large_block_can_absorb_only_editorial_bands(self):
        self.assertEqual(sizes([0, 5, 0, 1, 3, 2]), [5, 4, 2])
        self.assertEqual(sizes([5, 0, 6]), [5, 6])

    def test_recovered_editorial_geometry_and_partition(self):
        source, entry = example()
        b2 = group_b2(source, entry)
        page = group(b2, entry)
        verify_page(b2, page, entry)
        block, = page["blocks"]
        self.assertEqual(block["id"], "001/E01")
        self.assertEqual(block["source_b2_blocks"], [1, 2])
        self.assertEqual(block["text_lines"], 2)
        self.assertEqual(block["editorial"], [
            {"source_band": 1, "kind": "header", "box_prepared": [0, 0, 20, 10], "box_native": [30, 48, 50, 58]},
            {"source_band": 2, "kind": "basmala", "box_prepared": [0, 10, 20, 20], "box_native": [30, 58, 50, 68]},
        ])

    def test_duplicate_source_or_mismatched_editorial_is_rejected(self):
        source, entry = example()
        b2 = group_b2(source, entry)
        valid = group(b2, entry)
        changed = deepcopy(valid)
        changed["blocks"][0]["source_b2_blocks"] = [1, 1]
        with self.assertRaisesRegex(ValueError, "B2 gaps"):
            verify_page(b2, changed, entry)
        changed = deepcopy(valid)
        changed["blocks"][0]["editorial"][0]["kind"] = "basmala"
        with self.assertRaisesRegex(ValueError, "provenance"):
            verify_page(b2, changed, entry)
