import unittest

from tools.line_blocks import group, summary


def example():
    entry = {"image": 1, "pdf_page": 3, "prepared_size": [20, 40], "crop_box": [30, 48, 50, 88],
             "prepared_sha256": "png", "retained_rgb_sha256": "rgb"}
    kinds = ("header", "basmala", "text", "text")
    page = {"page": 1, "pdf_page": 3, "dimensions": [20, 40], "prepared_png_sha256": "png",
            "rgb_sha256_recomposed": "rgb", "bands": [
                {"band": i+1, "kind": kind, "box_prepared": [0, 10*i, 20, 10*i+10],
                 "box_native": [30, 48+10*i, 50, 58+10*i]} for i, kind in enumerate(kinds)],
            "cuts": [{"cut": i, "y": 10*i, "y_native": 48+10*i, "status": status}
                     for i, status in enumerate(("problematic", "safe", "doubtful"), 1)]}
    return page, entry


class LineBlocksTests(unittest.TestCase):
    def test_only_safe_cuts_remain_and_editorial_bands_are_not_text_rows(self):
        result = group(*example())
        self.assertEqual([b["box_prepared"] for b in result["blocks"]], [[0, 0, 20, 20], [0, 20, 20, 40]])
        self.assertEqual(result["blocks"][1]["box_native"], [30, 68, 50, 88])
        self.assertEqual(summary([result])["blocks_by_text_lines"], {0: 1, 2: 1})
        self.assertEqual(summary([result])["removed_cuts"], {"problematic": 1, "doubtful": 1})

    def test_cut_with_a_different_native_coordinate_is_rejected(self):
        page, entry = example()
        page["cuts"][1]["y_native"] += 1
        with self.assertRaisesRegex(ValueError, "invalid cut 2"):
            group(page, entry)
